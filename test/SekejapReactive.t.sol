// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;

import {Vm} from "forge-std/Vm.sol";
import {Fixture} from "./Fixture.sol";
import {MockSystem} from "./mocks/MockSystem.sol";
import {StopBook} from "../src/StopBook.sol";
import {SekejapReactive} from "../src/SekejapReactive.sol";
import {IReactive} from "reactive-lib/interfaces/IReactive.sol";
import {AbstractPayer} from "reactive-lib/base/AbstractPayer.sol";

/// @notice The reactive contract is fed the REAL logs that SekejapPool and StopBook emit in the same test (recorded with
///         `vm.recordLogs`), so a mismatch between the contracts' events and the reactive decoder shows up here.
contract SekejapReactiveTest is Fixture {
    address payable constant SYS = payable(0x8888888888888888888888888888888888888888);
    uint64 constant GAS = 900_000; // chains.base-sepolia.callback_gas_limit
    uint256 constant MAX_WATCHED = 64; // orders.max_watched
    uint256 constant RETRY = 30; // orders.retry_after_s
    uint16 constant SLIP = 500;
    uint256 constant PUSH = 2_100 ether; // about -4 % on the token0 price

    MockSystem sys;
    SekejapReactive rx;

    event Watching(uint256 indexed id, bool zeroForOne, StopBook.Kind kind, uint256 triggerPrice);
    event Dropped(uint256 indexed id, bool filled);
    event BookFull(uint256 indexed id);
    event SweepRefused(uint256 indexed originTx);

    function setUp() public override {
        super.setUp();
        vm.etch(SYS, address(new MockSystem()).code);
        sys = MockSystem(SYS);
        rx = new SekejapReactive{value: 1 ether}(
            block.chainid, address(pool), address(book), GAS, MAX_PER_SWEEP, MAX_WATCHED, RETRY
        );
        vm.recordLogs();
    }

    // ------------------------------------------------------------ helpers

    /// @dev Delivers every log recorded since the last call to `react`, as the Reactive Network would.
    function _relay() internal {
        _replay(vm.getRecordedLogs());
    }

    /// @dev The callback proxy replaces the first payload argument with the requesting contract (`rvm` here).
    function _deliver(uint256 i) internal {
        bytes memory p = sys.callbackAt(i).payload;
        bytes32 id = bytes32(uint256(uint160(rvm)));
        assembly ("memory-safe") {
            mstore(add(p, 36), id)
        }
        vm.prank(address(proxy));
        (bool ok,) = address(book).call(p);
        assertTrue(ok, "sweep reverted");
    }

    function _ids(uint256 a) internal pure returns (uint256[] memory ids) {
        ids = new uint256[](1);
        ids[0] = a;
    }

    // ------------------------------------------------------------ setup and access

    function test_constructorSubscribesSyncAndOrderEvents() public view {
        assertEq(sys.subscribedCount(), 4);
        uint256 ignore = 0xa65f96fc951c35ead38878e0f0b7a3c744a6f5ccc1476b313353ce31712313ad;
        uint256[4] memory topics = [
            uint256(0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1), // config topics.Sync
            uint256(StopBook.OrderPlaced.selector),
            uint256(StopBook.OrderCancelled.selector),
            uint256(StopBook.OrderExecuted.selector)
        ];
        for (uint256 i; i < 4; ++i) {
            (uint256 c, address a, uint256 t0_, uint256 t1_, uint256 t2_, uint256 t3_) = sys.subscribed(i);
            assertEq(c, block.chainid);
            assertEq(a, i == 0 ? address(pool) : address(book));
            assertEq(t0_, topics[i]);
            assertEq(t1_, ignore);
            assertEq(t2_, ignore);
            assertEq(t3_, ignore);
        }
    }

    function test_constructorRejectsBadConfig() public {
        vm.expectRevert(SekejapReactive.BadConfig.selector);
        new SekejapReactive(1, address(0), address(book), GAS, 8, 64, 30);
        vm.expectRevert(SekejapReactive.BadConfig.selector);
        new SekejapReactive(1, address(pool), address(book), 0, 8, 64, 30);
        vm.expectRevert(SekejapReactive.BadConfig.selector);
        new SekejapReactive(1, address(pool), address(book), GAS, 0, 64, 30);
    }

    function test_reactOnlyFromSystem() public {
        IReactive.LogRecord memory r;
        vm.expectRevert(abi.encodeWithSelector(AbstractPayer.NotAuthorized.selector, address(this), SYS));
        rx.react(r);
    }

    function test_withdrawOnlyOwner() public {
        vm.prank(alice);
        vm.expectRevert(SekejapReactive.NotOwner.selector);
        rx.withdraw(payable(alice), 1);
        rx.withdraw(payable(alice), 0.4 ether);
        assertEq(alice.balance, 0.4 ether);
    }

    // ------------------------------------------------------------ the loop

    function test_placedOrderIsMirrored() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        vm.expectEmit(address(rx));
        emit Watching(id, true, StopBook.Kind.StopLoss, pool.price(true) * 9_800 / 10_000);
        _relay();
        assertEq(rx.openCount(), 1);
        (bool zfo, StopBook.Kind kind,, uint32 index, uint256 trigger) = rx.watches(id);
        assertTrue(zfo);
        assertEq(uint8(kind), uint8(StopBook.Kind.StopLoss));
        assertEq(index, 1);
        assertEq(trigger, pool.price(true) * 9_800 / 10_000);
    }

    function test_noCrossingMeansNoCallback() public {
        _place(StopBook.Kind.StopLoss, -200, SLIP);
        _push(true, 500 ether); // about -1 %: above a -2 % stop
        _push(false, 3_000 ether); // up: a stop-loss never fires upward
        _relay();
        assertEq(sys.callbackCount(), 0);
    }

    function test_crossingRequestsOneCallbackWithExactPayload() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        _push(true, PUSH);
        _relay();
        assertEq(sys.callbackCount(), 1);
        MockSystem.CallbackConfiguration_V_1_0 memory cb = sys.callbackAt(0);
        assertEq(cb.chainId, block.chainid);
        assertEq(cb.recipient, address(book));
        assertEq(cb.gasLimit, GAS);
        assertEq(cb.payload, abi.encodeCall(StopBook.sweep, (address(0), _ids(id))));
    }

    function test_fullLoopFillsOrderAndDropsIt() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        _push(true, PUSH);
        _relay();
        uint256 before = t1.balanceOf(alice);
        _deliver(0);
        assertEq(uint8(_status(id)), uint8(StopBook.Status.Filled));
        assertGt(t1.balanceOf(alice), before + book.minOut(id) - 1);
        _relay(); // OrderExecuted + the sweep's Sync
        assertTrue(_saw(Dropped.selector, id, abi.encode(true)));
        assertEq(rx.openCount(), 0);
        assertEq(sys.callbackCount(), 1);
    }

    function test_takeProfitFiresUpward() public {
        uint256 id = _place(StopBook.Kind.TakeProfit, 200, SLIP);
        _push(true, 500 ether);
        _relay();
        assertEq(sys.callbackCount(), 0);
        _push(false, 3_000 ether);
        _relay();
        assertEq(sys.callbackCount(), 1);
        assertEq(sys.callbackAt(0).payload, abi.encodeCall(StopBook.sweep, (address(0), _ids(id))));
    }

    function test_repeatSyncWaitsForRetryWindow() public {
        _place(StopBook.Kind.StopLoss, -200, SLIP);
        _push(true, PUSH);
        _push(true, 10 ether);
        _relay(); // two crossing Syncs, one request
        assertEq(sys.callbackCount(), 1);
        vm.warp(block.timestamp + RETRY);
        _push(true, 10 ether);
        _relay();
        assertEq(sys.callbackCount(), 2);
    }

    function test_cancelledOrderIsNeverRequested() public {
        uint256 id = _place(StopBook.Kind.StopLoss, -200, SLIP);
        vm.prank(alice);
        book.cancel(id);
        _push(true, PUSH);
        _relay();
        assertTrue(_saw(Dropped.selector, id, abi.encode(false)));
        assertEq(rx.openCount(), 0);
        assertEq(sys.callbackCount(), 0);
    }

    function test_batchIsCappedAtMaxPerSweep() public {
        for (uint256 i; i < MAX_PER_SWEEP + 2; ++i) {
            _place(StopBook.Kind.StopLoss, -200, SLIP);
        }
        _push(true, PUSH);
        _relay();
        assertEq(sys.callbackCount(), 1);
        (, uint256[] memory ids) = abi.decode(_args(sys.callbackAt(0).payload), (address, uint256[]));
        assertEq(ids.length, MAX_PER_SWEEP);
        _push(true, 10 ether);
        _relay(); // the two left over go in the next request
        (, ids) = abi.decode(_args(sys.callbackAt(1).payload), (address, uint256[]));
        assertEq(ids.length, 2);
    }

    function test_foreignLogsAreIgnored() public {
        IReactive.LogRecord memory r;
        r.chainId = block.chainid + 1;
        r.contractAddress = address(pool);
        r.topic0 = rx.TOPIC_SYNC();
        r.data = abi.encode(uint112(1), uint112(1e30));
        vm.startPrank(SYS);
        rx.react(r); // wrong chain
        r.chainId = block.chainid;
        r.contractAddress = alice;
        rx.react(r); // wrong contract
        vm.stopPrank();
        assertEq(sys.callbackCount(), 0);
    }

    function test_bookFullAndReplayedPlaceAreHandled() public {
        SekejapReactive small = new SekejapReactive(block.chainid, address(pool), address(book), GAS, 8, 1, RETRY);
        rx = small;
        _place(StopBook.Kind.StopLoss, -200, SLIP);
        _place(StopBook.Kind.StopLoss, -300, SLIP);
        Vm.Log[] memory logs = vm.getRecordedLogs();
        vm.recordLogs();
        _replay(logs);
        assertTrue(_saw(BookFull.selector, 2, ""));
        _replay(logs); // same logs again: no duplicate entry
        assertEq(small.openCount(), 1);
    }

    function test_refusedRequestIsRetriedOnNextSync() public {
        _place(StopBook.Kind.StopLoss, -200, SLIP);
        sys.setFailCallback(true);
        _push(true, PUSH);
        _relay();
        assertTrue(_saw(SweepRefused.selector, type(uint256).max, ""));
        sys.setFailCallback(false);
        _push(true, 10 ether);
        _relay(); // no retry wait: the refused request never counted
        assertEq(sys.callbackCount(), 1);
    }

    /// @dev The mirror's decision on a Sync must match StopBook's own on-chain check for any price move.
    function testFuzz_mirrorAgreesWithBook(uint256 offset, uint256 amount, bool down, bool takeProfit) public {
        int256 bps = int256(bound(offset, 1, 2_000));
        StopBook.Kind kind = takeProfit ? StopBook.Kind.TakeProfit : StopBook.Kind.StopLoss;
        uint256 id = _place(kind, takeProfit ? bps : -bps, SLIP);
        _push(down, bound(amount, 1 ether, 30_000 ether));
        _relay();
        assertEq(sys.callbackCount() == 1, book.crossed(id));
    }

    /// @dev Whether `rx` emitted `sig` (with `topic1`, unless it is max; with `data`, unless empty) since the last read.
    function _saw(bytes32 sig, uint256 topic1, bytes memory data) internal returns (bool) {
        Vm.Log[] memory logs = vm.getRecordedLogs();
        for (uint256 i; i < logs.length; ++i) {
            Vm.Log memory l = logs[i];
            if (l.emitter != address(rx) || l.topics[0] != sig) continue;
            if (topic1 != type(uint256).max && uint256(l.topics[1]) != topic1) continue;
            if (data.length != 0 && keccak256(l.data) != keccak256(data)) continue;
            return true;
        }
        return false;
    }

    function _args(bytes memory payload) internal pure returns (bytes memory a) {
        a = new bytes(payload.length - 4);
        for (uint256 i; i < a.length; ++i) {
            a[i] = payload[i + 4];
        }
    }

    function _replay(Vm.Log[] memory logs) internal {
        for (uint256 i; i < logs.length; ++i) {
            Vm.Log memory l = logs[i];
            IReactive.LogRecord memory r;
            r.chainId = block.chainid;
            r.contractAddress = l.emitter;
            if (l.topics.length > 0) r.topic0 = uint256(l.topics[0]);
            if (l.topics.length > 1) r.topic1 = uint256(l.topics[1]);
            if (l.topics.length > 2) r.topic2 = uint256(l.topics[2]);
            if (l.topics.length > 3) r.topic3 = uint256(l.topics[3]);
            r.data = l.data;
            r.blockNumber = block.number;
            r.txHash = uint256(keccak256(abi.encode(i, l.data)));
            vm.prank(SYS);
            rx.react(r);
        }
    }
}
