// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;

import {Fixture} from "./Fixture.sol";
import {StopBook} from "../src/StopBook.sol";
import {AbstractPayer} from "reactive-lib/base/AbstractPayer.sol";
import {AbstractCallback} from "reactive-lib/base/AbstractCallback.sol";

contract StopBookTest is Fixture {
    uint16 constant SLIP = 500;
    uint256 constant PUSH = 2_100 ether; // about -4 % on the token0 price, like orders.demo_push_bps

    event OrderPlaced(
        uint256 indexed id,
        address indexed owner,
        bool zeroForOne,
        StopBook.Kind kind,
        uint256 amountIn,
        uint256 triggerPrice,
        uint16 slippageBps
    );
    event OrderExecuted(uint256 indexed id, address indexed owner, uint256 amountIn, uint256 amountOut, uint256 price);
    event OrderSkipped(uint256 indexed id, StopBook.Skip reason, uint256 price);

    function test_placeEscrowsAndEmits() public {
        vm.expectEmit(address(book));
        emit OrderPlaced(1, alice, true, StopBook.Kind.StopLoss, AMOUNT, 0.98e18, SLIP);
        vm.prank(alice);
        uint256 id = book.place(true, StopBook.Kind.StopLoss, AMOUNT, 0.98e18, SLIP);
        assertEq(id, 1);
        assertEq(t0.balanceOf(address(book)), AMOUNT);
        assertEq(uint8(_status(id)), uint8(StopBook.Status.Open));
    }

    function test_placeRejectsBadOrders() public {
        vm.startPrank(alice);
        vm.expectRevert(StopBook.BadOrder.selector);
        book.place(true, StopBook.Kind.StopLoss, 0, 1e18, SLIP);
        vm.expectRevert(StopBook.BadOrder.selector);
        book.place(true, StopBook.Kind.StopLoss, AMOUNT, 0, SLIP);
        vm.expectRevert(StopBook.BadOrder.selector);
        book.place(true, StopBook.Kind.StopLoss, AMOUNT, 1e18, 10_001);
        uint256 tooHigh = book.MAX_TRIGGER() + 1;
        vm.expectRevert(StopBook.BadOrder.selector);
        book.place(true, StopBook.Kind.StopLoss, AMOUNT, tooHigh, SLIP);
        vm.stopPrank();
    }

    function test_cancelReturnsEscrowOnce() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        uint256 before = t0.balanceOf(alice);
        vm.prank(whale);
        vm.expectRevert(StopBook.NotOrderOwner.selector);
        book.cancel(id);
        vm.prank(alice);
        book.cancel(id);
        assertEq(t0.balanceOf(alice), before + AMOUNT);
        vm.prank(alice);
        vm.expectRevert(StopBook.OrderNotOpen.selector);
        book.cancel(id);
    }

    function test_stopLossSellsAfterPriceCrosses() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        _push(true, PUSH);
        assertTrue(book.crossed(id));
        uint256 expected = pool.getAmountOut(true, AMOUNT);
        uint256 before = t1.balanceOf(alice);
        vm.expectEmit(address(book));
        emit OrderExecuted(id, alice, AMOUNT, expected, pool.price(true));
        _sweep(id);
        assertEq(uint8(_status(id)), uint8(StopBook.Status.Filled));
        assertEq(t1.balanceOf(alice), before + expected);
        assertGe(expected, book.minOut(id));
        assertEq(t0.balanceOf(address(book)), 0);
    }

    function test_takeProfitSellsAfterPriceRises() public {
        uint256 id = _place(StopBook.Kind.TakeProfit, 200, SLIP);
        _push(false, PUSH); // whale buys token0, its price rises
        uint256 before = t1.balanceOf(alice);
        _sweep(id);
        assertEq(uint8(_status(id)), uint8(StopBook.Status.Filled));
        assertGt(t1.balanceOf(alice), before);
    }

    function test_sweepRejectsCallerOtherThanProxy() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        _push(true, PUSH);
        uint256[] memory ids = new uint256[](1);
        ids[0] = id;
        vm.prank(whale);
        vm.expectRevert(abi.encodeWithSelector(AbstractPayer.NotAuthorized.selector, whale, address(proxy)));
        book.sweep(rvm, ids);
        assertEq(uint8(_status(id)), uint8(StopBook.Status.Open));
    }

    function test_sweepRejectsUnknownReactiveSender() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        _push(true, PUSH);
        uint256[] memory ids = new uint256[](1);
        ids[0] = id;
        vm.prank(address(proxy));
        vm.expectRevert(abi.encodeWithSelector(AbstractCallback.CallbackNotAuthorized.selector, whale, rvm));
        book.sweep(whale, ids);
    }

    function test_notCrossedMeansNoSale() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        _push(true, 500 ether); // about -1 %: above the -2 % trigger
        vm.expectEmit(address(book));
        emit OrderSkipped(id, StopBook.Skip.NotCrossed, pool.price(true));
        _sweep(id);
        assertEq(uint8(_status(id)), uint8(StopBook.Status.Open));
        assertEq(t0.balanceOf(address(book)), AMOUNT);
    }

    function test_slippageFailureKeepsOrderOpen() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, 50); // 0.5 % floor below the trigger
        _push(true, PUSH); // price gaps ~2 % past the trigger
        vm.expectEmit(address(book));
        emit OrderSkipped(id, StopBook.Skip.Slippage, pool.price(true));
        _sweep(id);
        assertEq(uint8(_status(id)), uint8(StopBook.Status.Open));
        assertEq(t0.balanceOf(address(book)), AMOUNT);
    }

    function test_secondSweepOfFilledOrderIsNoop() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        _push(true, PUSH);
        _sweep(id);
        uint256 bal = t1.balanceOf(alice);
        vm.expectEmit(address(book));
        emit OrderSkipped(id, StopBook.Skip.NotOpen, 0);
        _sweep(id);
        assertEq(t1.balanceOf(alice), bal);
    }

    function test_cancelledOrderIsNeverSold() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        vm.prank(alice);
        book.cancel(id);
        _push(true, PUSH);
        _sweep(id);
        assertEq(uint8(_status(id)), uint8(StopBook.Status.Cancelled));
    }

    function test_sweepHandlesAtMostMaxPerSweep() public {
        uint256[] memory ids = new uint256[](MAX_PER_SWEEP + 2);
        for (uint256 i; i < ids.length; ++i) {
            vm.prank(alice);
            ids[i] = book.place(true, StopBook.Kind.StopLoss, 10 ether, 0.98e18, SLIP);
        }
        _push(true, PUSH);
        vm.prank(address(proxy));
        book.sweep(rvm, ids);
        assertEq(uint8(_status(ids[MAX_PER_SWEEP - 1])), uint8(StopBook.Status.Filled));
        assertEq(uint8(_status(ids[MAX_PER_SWEEP])), uint8(StopBook.Status.Open));
    }

    function test_coverDebtPaysProxy() public {
        vm.deal(address(book), 1 ether);
        proxy.setDebt(address(book), 0.1 ether);
        book.coverDebt();
        assertEq(address(proxy).balance, 0.1 ether);
    }

    /// @dev Full-slippage orders isolate the trigger rule: sold exactly when the re-read price satisfies it.
    function testFuzz_executesIffCrossed(uint256 triggerBps, uint256 push, bool down, bool stop) public {
        triggerBps = bound(triggerBps, 9_000, 11_000);
        push = bound(push, 0, 8_000 ether);
        StopBook.Kind kind = stop ? StopBook.Kind.StopLoss : StopBook.Kind.TakeProfit;
        uint256 id = _place(kind, int256(triggerBps) - 10_000, 10_000);
        if (push >= 1 ether) _push(down, push);
        (,,,,,, uint256 trigger) = book.orders(id);
        uint256 p = pool.price(true);
        bool shouldSell = stop ? p <= trigger : p >= trigger;
        _sweep(id);
        assertEq(_status(id) == StopBook.Status.Filled, shouldSell);
    }
}
