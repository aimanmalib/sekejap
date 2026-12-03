// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;

import {AbstractReactive} from "reactive-lib/base/AbstractReactive.sol";
import {ISystemContract} from "reactive-lib/interfaces/ISystemContract.sol";
import {StopBook} from "./StopBook.sol";

/// @title SekejapReactive
/// @notice Runs on Reactive Lasna. Mirrors the open orders of one `StopBook` on Base Sepolia from its events, watches
///         the pool's Uniswap-V2 `Sync(uint112,uint112)` log, and when a reserve update crosses an order's trigger it
///         requests one callback to `StopBook.sweep` with every crossed order id (up to `maxPerSweep`).
/// @dev `react()` never reverts for a log it does not handle, because a reverted reactive transaction is still billed.
///      The local book is a hint only: `sweep` re-reads the pool price, so a stale mirror can waste a callback but
///      cannot sell an order that is not crossed.
contract SekejapReactive is AbstractReactive {
    /// @dev Uniswap V2 pair event; any V2-compatible pool emits the same topic.
    uint256 public constant TOPIC_SYNC = uint256(keccak256("Sync(uint112,uint112)"));
    uint256 public constant TOPIC_PLACED =
        uint256(keccak256("OrderPlaced(uint256,address,bool,uint8,uint256,uint256,uint16)"));
    uint256 public constant TOPIC_CANCELLED = uint256(keccak256("OrderCancelled(uint256,address)"));
    uint256 public constant TOPIC_EXECUTED =
        uint256(keccak256("OrderExecuted(uint256,address,uint256,uint256,uint256)"));

    struct Watch {
        bool zeroForOne;
        StopBook.Kind kind;
        uint64 requestedAt; // Lasna timestamp of the last sweep request, 0 = never
        uint32 index; // position in `_open` plus one, 0 = not watched
        uint256 triggerPrice;
    }

    uint256 public immutable originChainId;
    address public immutable pool;
    address public immutable book;
    uint64 public immutable callbackGas;
    uint256 public immutable maxPerSweep;
    uint256 public immutable maxWatched;
    /// @notice Seconds before an order already requested may be requested again (a slippage skip leaves it open).
    uint256 public immutable retryAfter;
    address public immutable owner;

    mapping(uint256 id => Watch) public watches;
    uint256[] internal _open;

    event Watching(uint256 indexed id, bool zeroForOne, StopBook.Kind kind, uint256 triggerPrice);
    event Dropped(uint256 indexed id, bool filled);
    event BookFull(uint256 indexed id);
    /// @notice One per callback request; `originTx` links this Lasna transaction to the Base Sepolia `Sync` that caused it.
    event SweepRequested(uint256 indexed originTx, uint256 originBlock, uint256 price0, uint256 price1, uint256[] ids);
    event SweepRefused(uint256 indexed originTx);
    event Withdrawn(address indexed to, uint256 amount);

    error NotOwner();
    error BadConfig();
    error WithdrawFailed();

    constructor(
        uint256 originChainId_,
        address pool_,
        address book_,
        uint64 callbackGas_,
        uint256 maxPerSweep_,
        uint256 maxWatched_,
        uint256 retryAfter_
    ) payable {
        if (pool_ == address(0) || book_ == address(0) || callbackGas_ == 0) revert BadConfig();
        if (maxPerSweep_ == 0 || maxWatched_ == 0 || maxWatched_ > type(uint32).max) revert BadConfig();
        originChainId = originChainId_;
        pool = pool_;
        book = book_;
        callbackGas = callbackGas_;
        maxPerSweep = maxPerSweep_;
        maxWatched = maxWatched_;
        retryAfter = retryAfter_;
        owner = msg.sender;
        SYSTEM.subscribe(originChainId_, pool_, TOPIC_SYNC, REACTIVE_IGNORE, REACTIVE_IGNORE, REACTIVE_IGNORE);
        SYSTEM.subscribe(originChainId_, book_, TOPIC_PLACED, REACTIVE_IGNORE, REACTIVE_IGNORE, REACTIVE_IGNORE);
        SYSTEM.subscribe(originChainId_, book_, TOPIC_CANCELLED, REACTIVE_IGNORE, REACTIVE_IGNORE, REACTIVE_IGNORE);
        SYSTEM.subscribe(originChainId_, book_, TOPIC_EXECUTED, REACTIVE_IGNORE, REACTIVE_IGNORE, REACTIVE_IGNORE);
    }

    /// @notice Entry point for the Reactive system: one origin-chain log per call.
    function react(LogRecord calldata log) external onlySystem {
        if (log.chainId != originChainId) return;
        if (log.contractAddress == pool) {
            if (log.topic0 == TOPIC_SYNC) _onSync(log);
        } else if (log.contractAddress == book) {
            if (log.topic0 == TOPIC_PLACED) _onPlaced(log);
            else if (log.topic0 == TOPIC_CANCELLED) _drop(log.topic1, false);
            else if (log.topic0 == TOPIC_EXECUTED) _drop(log.topic1, true);
        }
    }

    /// @notice Number of orders currently mirrored.
    function openCount() external view returns (uint256) {
        return _open.length;
    }

    /// @notice Ids of the mirrored orders, in no particular order.
    function openIds() external view returns (uint256[] memory) {
        return _open;
    }

    /// @notice Pays this contract's debt to the system contract from its balance. Anyone may call it.
    function coverDebt() external {
        _coverDebt();
    }

    /// @notice Returns unspent lREACT to `to`.
    function withdraw(address payable to, uint256 amount) external {
        if (msg.sender != owner) revert NotOwner();
        (bool ok,) = to.call{value: amount}("");
        if (!ok) revert WithdrawFailed();
        emit Withdrawn(to, amount);
    }

    // ---------------------------------------------------------------- handlers

    function _onPlaced(LogRecord calldata log) internal {
        uint256 id = log.topic1;
        if (watches[id].index != 0) return; // replayed log
        (bool zeroForOne, StopBook.Kind kind,, uint256 trigger,) =
            abi.decode(log.data, (bool, StopBook.Kind, uint256, uint256, uint16));
        if (_open.length >= maxWatched) {
            emit BookFull(id);
            return;
        }
        _open.push(id);
        watches[id] = Watch({
            zeroForOne: zeroForOne,
            kind: kind,
            requestedAt: 0,
            // forge-lint: disable-next-line(unsafe-typecast)
            index: uint32(_open.length), // bounded by maxWatched <= type(uint32).max
            triggerPrice: trigger
        });
        emit Watching(id, zeroForOne, kind, trigger);
    }

    function _drop(uint256 id, bool filled) internal {
        uint256 idx = watches[id].index;
        if (idx == 0) return;
        uint256 last = _open[_open.length - 1];
        _open[idx - 1] = last;
        watches[last].index = uint32(idx);
        _open.pop();
        delete watches[id];
        emit Dropped(id, filled);
    }

    function _onSync(LogRecord calldata log) internal {
        (uint112 r0, uint112 r1) = abi.decode(log.data, (uint112, uint112));
        if (r0 == 0 || r1 == 0) return;
        // Same formula as SekejapPool.price: output units per input unit, 1e18-scaled.
        uint256 p0 = uint256(r1) * 1e18 / r0; // selling token0
        uint256 p1 = uint256(r0) * 1e18 / r1; // selling token1
        uint256[] memory ids = new uint256[](maxPerSweep);
        uint256 n;
        for (uint256 i; i < _open.length && n < maxPerSweep; ++i) {
            uint256 id = _open[i];
            Watch storage w = watches[id];
            if (!crosses(w.kind, w.triggerPrice, w.zeroForOne ? p0 : p1)) continue;
            if (w.requestedAt != 0 && block.timestamp < uint256(w.requestedAt) + retryAfter) continue;
            ids[n++] = id;
        }
        if (n == 0) return;
        assembly ("memory-safe") {
            mstore(ids, n)
        }
        _request(log, p0, p1, ids);
    }

    function _request(LogRecord calldata log, uint256 p0, uint256 p1, uint256[] memory ids) internal {
        // The proxy overwrites the first argument with this contract's address (the RVM id).
        bytes memory payload = abi.encodeCall(StopBook.sweep, (address(0), ids));
        ISystemContract.CallbackConfiguration_V_1_0 memory cfg = ISystemContract.CallbackConfiguration_V_1_0({
            chainId: originChainId, recipient: book, gasLimit: callbackGas, payload: payload
        });
        try SYSTEM.requestCallbackV_1_0(cfg) {
            for (uint256 i; i < ids.length; ++i) {
                watches[ids[i]].requestedAt = uint64(block.timestamp);
            }
            emit SweepRequested(log.txHash, log.blockNumber, p0, p1, ids);
        } catch {
            emit SweepRefused(log.txHash);
        }
    }

    /// @notice Trigger rule shared with `StopBook`: a stop-loss fires at or below, a take-profit at or above.
    function crosses(StopBook.Kind kind, uint256 trigger, uint256 p) public pure returns (bool) {
        return kind == StopBook.Kind.StopLoss ? p <= trigger : p >= trigger;
    }
}
