// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;

import {IERC20Min} from "./IERC20Min.sol";

/// @title SekejapPool
/// @notice Constant-product (x*y=k) pool in the Uniswap V2 style. It emits `Sync(uint112,uint112)` with the exact V2
///         signature after every reserve change, so the reactive contract that watches it would watch any V2 pair.
/// @dev Testnet demo pool: liquidity is added by the deployer only and there are no LP shares.
contract SekejapPool {
    IERC20Min public immutable token0;
    IERC20Min public immutable token1;
    uint256 public immutable feeBps;
    address public immutable owner;

    uint112 public reserve0;
    uint112 public reserve1;

    event Sync(uint112 reserve0, uint112 reserve1);
    event Swap(address indexed sender, bool zeroForOne, uint256 amountIn, uint256 amountOut, address indexed to);

    error NotOwner();
    error BadFee();
    error ZeroAmount();
    error NoLiquidity();
    error Slippage(uint256 amountOut, uint256 minOut);
    error Overflow();
    error TransferFailed();

    constructor(IERC20Min token0_, IERC20Min token1_, uint256 feeBps_) {
        if (feeBps_ >= 10_000) revert BadFee();
        token0 = token0_;
        token1 = token1_;
        feeBps = feeBps_;
        owner = msg.sender;
    }

    /// @notice Deposits both tokens (pulled from the owner) and syncs the reserves.
    function addLiquidity(uint256 amount0, uint256 amount1) external {
        if (msg.sender != owner) revert NotOwner();
        _setReserves(uint256(reserve0) + amount0, uint256(reserve1) + amount1);
        _pull(token0, amount0);
        _pull(token1, amount1);
    }

    /// @notice Price of the input side in output units, 1e18-scaled, at the current reserves.
    function price(bool zeroForOne) public view returns (uint256) {
        (uint256 rIn, uint256 rOut) = zeroForOne ? (reserve0, reserve1) : (reserve1, reserve0);
        if (rIn == 0) revert NoLiquidity();
        return rOut * 1e18 / rIn;
    }

    /// @notice Output of a swap of `amountIn` at the current reserves, after the fee (V2 formula).
    function getAmountOut(bool zeroForOne, uint256 amountIn) public view returns (uint256) {
        (uint256 rIn, uint256 rOut) = zeroForOne ? (reserve0, reserve1) : (reserve1, reserve0);
        if (rIn == 0 || rOut == 0) revert NoLiquidity();
        uint256 inWithFee = amountIn * (10_000 - feeBps);
        return inWithFee * rOut / (rIn * 10_000 + inWithFee);
    }

    /// @notice Sells `amountIn` of one token (pulled from the caller) and sends the output to `to`.
    function swap(bool zeroForOne, uint256 amountIn, uint256 minOut, address to) external returns (uint256 amountOut) {
        if (amountIn == 0) revert ZeroAmount();
        amountOut = getAmountOut(zeroForOne, amountIn);
        if (amountOut < minOut || amountOut == 0) revert Slippage(amountOut, minOut);
        // Effects (reserves + events) before interactions: a token callback cannot observe or reorder stale state.
        if (zeroForOne) _setReserves(uint256(reserve0) + amountIn, uint256(reserve1) - amountOut);
        else _setReserves(uint256(reserve0) - amountOut, uint256(reserve1) + amountIn);
        emit Swap(msg.sender, zeroForOne, amountIn, amountOut, to);
        (IERC20Min tIn, IERC20Min tOut) = zeroForOne ? (token0, token1) : (token1, token0);
        _pull(tIn, amountIn);
        if (!tOut.transfer(to, amountOut)) revert TransferFailed();
    }

    function _pull(IERC20Min token, uint256 amount) private {
        if (!token.transferFrom(msg.sender, address(this), amount)) revert TransferFailed();
    }

    /// @dev Reserves are tracked arithmetically (no donations/skim in a demo pool), so `Sync` is emitted before any
    ///      token transfer and always equals the reserves the next reader sees.
    function _setReserves(uint256 r0, uint256 r1) private {
        if (r0 > type(uint112).max || r1 > type(uint112).max) revert Overflow();
        // forge-lint: disable-next-line(unsafe-typecast)
        reserve0 = uint112(r0); // bounded above
        // forge-lint: disable-next-line(unsafe-typecast)
        reserve1 = uint112(r1); // bounded above
        emit Sync(reserve0, reserve1);
    }
}
