// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;

import {Test} from "forge-std/Test.sol";
import {TestToken} from "../src/TestToken.sol";
import {SekejapPool} from "../src/SekejapPool.sol";
import {StopBook} from "../src/StopBook.sol";
import {IERC20Min} from "../src/IERC20Min.sol";
import {MockProxy} from "./mocks/MockProxy.sol";

/// @notice Shared deployment: two tokens, a 100k/100k pool (price 1.0), a StopBook wired to a mock callback proxy.
///         Values mirror config/sekejap.json (pool reserves, fee, max_per_sweep); the contracts take them as arguments.
abstract contract Fixture is Test {
    uint256 constant SUPPLY = 1_000_000 ether;
    uint256 constant RESERVE = 100_000 ether;
    uint256 constant FEE_BPS = 30;
    uint256 constant MAX_PER_SWEEP = 8;
    uint128 constant AMOUNT = 1_000 ether;

    TestToken t0;
    TestToken t1;
    SekejapPool pool;
    StopBook book;
    MockProxy proxy;
    address rvm = makeAddr("reactive");
    address alice = makeAddr("alice");
    address whale = makeAddr("whale");

    function setUp() public virtual {
        t0 = new TestToken("Sekejap Test A", "SKA", SUPPLY, address(this));
        t1 = new TestToken("Sekejap Test B", "SKB", SUPPLY, address(this));
        pool = new SekejapPool(IERC20Min(address(t0)), IERC20Min(address(t1)), FEE_BPS);
        t0.approve(address(pool), type(uint256).max);
        t1.approve(address(pool), type(uint256).max);
        pool.addLiquidity(RESERVE, RESERVE);
        proxy = new MockProxy();
        book = new StopBook(address(proxy), rvm, pool, MAX_PER_SWEEP);
        _fund(alice);
        _fund(whale);
    }

    function _fund(address who) internal {
        t0.transfer(who, 100_000 ether);
        t1.transfer(who, 100_000 ether);
        vm.startPrank(who);
        t0.approve(address(book), type(uint256).max);
        t1.approve(address(book), type(uint256).max);
        t0.approve(address(pool), type(uint256).max);
        t1.approve(address(pool), type(uint256).max);
        vm.stopPrank();
    }

    /// @dev Alice sells token0 with a trigger `bps` away from the current price (negative = below).
    function _place(StopBook.Kind kind, int256 bps, uint16 slippageBps) internal returns (uint256 id) {
        uint256 trigger = uint256(int256(pool.price(true)) * (10_000 + bps) / 10_000);
        vm.prank(alice);
        id = book.place(true, kind, AMOUNT, trigger, slippageBps);
    }

    /// @dev The whale moves the token0 price: selling token0 pushes it down, buying pushes it up.
    function _push(bool down, uint256 amountIn) internal {
        vm.prank(whale);
        pool.swap(down, amountIn, 0, whale);
    }

    function _sweep(uint256 id) internal {
        uint256[] memory ids = new uint256[](1);
        ids[0] = id;
        vm.prank(address(proxy));
        book.sweep(rvm, ids);
    }

    function _status(uint256 id) internal view returns (StopBook.Status s) {
        (,,, s,,,) = book.orders(id);
    }
}
