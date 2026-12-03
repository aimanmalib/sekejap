// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;

import {Test} from "forge-std/Test.sol";
import {StopBook} from "../src/StopBook.sol";
import {SekejapReactive} from "../src/SekejapReactive.sol";

/// @notice The latency scripts filter logs by the topics written in config/sekejap.json (Python's stdlib has no
///         keccak). This test recomputes every one, so a renamed event or a typo in config turns the suite red.
contract ConfigTopicsTest is Test {
    string internal json;

    function setUp() public {
        json = vm.readFile(string.concat(vm.projectRoot(), "/config/sekejap.json"));
    }

    function _check(string memory sig) internal view {
        assertEq(_topic(sig), keccak256(bytes(sig)), sig);
    }

    function test_configTopicsAreTheEventSignatures() public view {
        string[] memory keys = vm.parseJsonKeys(json, ".topics");
        assertEq(keys.length, 5);
        for (uint256 i; i < keys.length; ++i) {
            _check(keys[i]);
        }
    }

    function _topic(string memory sig) internal view returns (bytes32) {
        return vm.parseJsonBytes32(json, string.concat(".topics['", sig, "']"));
    }

    function test_configTopicsAreTheContractsEvents() public view {
        assertEq(
            _topic("OrderPlaced(uint256,address,bool,uint8,uint256,uint256,uint16)"), StopBook.OrderPlaced.selector
        );
        assertEq(_topic("OrderExecuted(uint256,address,uint256,uint256,uint256)"), StopBook.OrderExecuted.selector);
        assertEq(_topic("OrderSkipped(uint256,uint8,uint256)"), StopBook.OrderSkipped.selector);
        assertEq(
            _topic("SweepRequested(uint256,uint256,uint256,uint256,uint256[])"), SekejapReactive.SweepRequested.selector
        );
    }
}
