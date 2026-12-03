// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;

import {AbstractCallback} from "reactive-lib/base/AbstractCallback.sol";
import {IPayable} from "reactive-lib/interfaces/IPayable.sol";
import {IERC20Min} from "./IERC20Min.sol";
import {SekejapPool} from "./SekejapPool.sol";

/// @title StopBook
/// @notice Stop-loss and take-profit orders on one SekejapPool. Users escrow the token they want to sell; the reactive
///         contract on Reactive Lasna calls `sweep` through the Base Sepolia callback proxy when the pool price crosses
///         an order's trigger. `sweep` re-reads the price on-chain and enforces a minimum output before selling.
/// @dev Prices are "output per input", 1e18-scaled, as returned by `SekejapPool.price(zeroForOne)`.
contract StopBook is AbstractCallback {
    enum Kind {
        StopLoss, // sell when price <= trigger
        TakeProfit // sell when price >= trigger
    }

    enum Status {
        None,
        Open,
        Filled,
        Cancelled
    }

    /// @dev Why `sweep` left an order untouched; emitted so every callback is explainable on-chain.
    enum Skip {
        NotOpen,
        NotCrossed,
        Slippage
    }

    struct Order {
        address owner;
        bool zeroForOne;
        Kind kind;
        Status status;
        uint16 slippageBps;
        uint128 amountIn;
        uint256 triggerPrice;
    }

    /// @dev Caps the trigger so `minOut` cannot overflow (uint128 amount x uint112 price x 1e4 < 2^256).
    uint256 public constant MAX_TRIGGER = type(uint112).max;

    SekejapPool public immutable pool;
    uint256 public immutable maxPerSweep;
    uint256 public nextId = 1;
    mapping(uint256 => Order) public orders;

    event OrderPlaced(
        uint256 indexed id,
        address indexed owner,
        bool zeroForOne,
        Kind kind,
        uint256 amountIn,
        uint256 triggerPrice,
        uint16 slippageBps
    );
    event OrderCancelled(uint256 indexed id, address indexed owner);
    event OrderExecuted(uint256 indexed id, address indexed owner, uint256 amountIn, uint256 amountOut, uint256 price);
    event OrderSkipped(uint256 indexed id, Skip reason, uint256 price);

    error BadOrder();
    error NotOrderOwner();
    error OrderNotOpen();
    error BadMaxPerSweep();

    constructor(address callbackProxy, address callbackSender, SekejapPool pool_, uint256 maxPerSweep_)
        AbstractCallback(IPayable(payable(callbackProxy)), callbackSender)
    {
        if (maxPerSweep_ == 0) revert BadMaxPerSweep();
        pool = pool_;
        maxPerSweep = maxPerSweep_;
        if (!pool_.token0().approve(address(pool_), type(uint256).max)) revert TransferFailed();
        if (!pool_.token1().approve(address(pool_), type(uint256).max)) revert TransferFailed();
    }

    /// @notice Escrows `amountIn` of the input token and opens an order.
    function place(bool zeroForOne, Kind kind, uint128 amountIn, uint256 triggerPrice, uint16 slippageBps)
        external
        returns (uint256 id)
    {
        if (amountIn == 0 || triggerPrice == 0 || triggerPrice > MAX_TRIGGER || slippageBps > 10_000) {
            revert BadOrder();
        }
        id = nextId++;
        orders[id] = Order(msg.sender, zeroForOne, kind, Status.Open, slippageBps, amountIn, triggerPrice);
        emit OrderPlaced(id, msg.sender, zeroForOne, kind, amountIn, triggerPrice, slippageBps);
        if (!_tokenIn(zeroForOne).transferFrom(msg.sender, address(this), amountIn)) revert TransferFailed();
    }

    /// @notice Closes an open order and returns the escrow to its owner.
    function cancel(uint256 id) external {
        Order storage o = orders[id];
        if (o.owner != msg.sender) revert NotOrderOwner();
        if (o.status != Status.Open) revert OrderNotOpen();
        o.status = Status.Cancelled;
        emit OrderCancelled(id, msg.sender);
        if (!_tokenIn(o.zeroForOne).transfer(msg.sender, o.amountIn)) revert TransferFailed();
    }

    /// @notice Reactive callback. The proxy overwrites `rvm` with the reactive contract that requested the callback.
    /// @param ids Orders the reactive contract saw cross; at most `maxPerSweep` are handled per call.
    function sweep(address rvm, uint256[] calldata ids) external onlyServiceProvider onlyCallbackSender(rvm) {
        uint256 n = ids.length < maxPerSweep ? ids.length : maxPerSweep;
        for (uint256 i; i < n; ++i) {
            _execute(ids[i]);
        }
    }

    /// @notice Pays this contract's outstanding callback debt from its own balance.
    function coverDebt() external {
        _coverDebt();
    }

    /// @notice Minimum output for an order: the trigger price less the order's slippage allowance.
    function minOut(uint256 id) public view returns (uint256) {
        Order storage o = orders[id];
        return uint256(o.amountIn) * o.triggerPrice * (10_000 - o.slippageBps) / (1e18 * 10_000);
    }

    /// @notice Whether the current pool price satisfies an order's trigger.
    function crossed(uint256 id) public view returns (bool) {
        Order storage o = orders[id];
        return _crossed(o, pool.price(o.zeroForOne));
    }

    function _execute(uint256 id) private {
        Order storage o = orders[id];
        if (o.status != Status.Open) {
            emit OrderSkipped(id, Skip.NotOpen, 0);
            return;
        }
        uint256 p = pool.price(o.zeroForOne);
        if (!_crossed(o, p)) {
            emit OrderSkipped(id, Skip.NotCrossed, p);
            return;
        }
        uint256 floor = minOut(id);
        uint256 out = pool.getAmountOut(o.zeroForOne, o.amountIn);
        if (out < floor) {
            emit OrderSkipped(id, Skip.Slippage, p);
            return;
        }
        o.status = Status.Filled;
        emit OrderExecuted(id, o.owner, o.amountIn, out, p);
        // The pool re-checks `floor`; output goes straight to the order owner.
        pool.swap(o.zeroForOne, o.amountIn, floor, o.owner);
    }

    function _crossed(Order storage o, uint256 p) private view returns (bool) {
        return o.kind == Kind.StopLoss ? p <= o.triggerPrice : p >= o.triggerPrice;
    }

    function _tokenIn(bool zeroForOne) private view returns (IERC20Min) {
        return zeroForOne ? pool.token0() : pool.token1();
    }
}
