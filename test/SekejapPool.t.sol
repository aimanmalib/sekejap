// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;

import {Fixture} from "./Fixture.sol";
import {SekejapPool} from "../src/SekejapPool.sol";

contract SekejapPoolTest is Fixture {
    event Sync(uint112 reserve0, uint112 reserve1);

    function test_syncHasUniswapV2Signature() public pure {
        // Same topic as config/sekejap.json "Sync(uint112,uint112)": any V2 pair is watchable by the reactive side.
        assertEq(SekejapPool.Sync.selector, 0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1);
    }

    function test_addLiquidityOnlyOwner() public {
        vm.prank(alice);
        vm.expectRevert(SekejapPool.NotOwner.selector);
        pool.addLiquidity(1, 1);
    }

    function test_swapMatchesV2FormulaAndSyncs() public {
        uint256 amountIn = 2_000 ether;
        uint256 expected = amountIn * 9_970 * RESERVE / (RESERVE * 10_000 + amountIn * 9_970);
        vm.expectEmit(address(pool));
        emit Sync(uint112(RESERVE + amountIn), uint112(RESERVE - expected));
        vm.prank(whale);
        uint256 out = pool.swap(true, amountIn, expected, whale);
        assertEq(out, expected);
        assertEq(t0.balanceOf(address(pool)), pool.reserve0());
        assertEq(t1.balanceOf(address(pool)), pool.reserve1());
        assertLt(pool.price(true), 1e18);
    }

    function test_swapRevertsBelowMinOut() public {
        uint256 out = pool.getAmountOut(true, 1 ether);
        vm.prank(whale);
        vm.expectRevert(abi.encodeWithSelector(SekejapPool.Slippage.selector, out, out + 1));
        pool.swap(true, 1 ether, out + 1, whale);
    }

    function testFuzz_swapKeepsReservesEqualToBalances(uint96 amountIn, bool zeroForOne) public {
        amountIn = uint96(bound(amountIn, 1e6, 50_000 ether));
        uint256 kBefore = uint256(pool.reserve0()) * pool.reserve1();
        vm.prank(whale);
        pool.swap(zeroForOne, amountIn, 0, whale);
        assertEq(t0.balanceOf(address(pool)), pool.reserve0());
        assertEq(t1.balanceOf(address(pool)), pool.reserve1());
        assertGe(uint256(pool.reserve0()) * pool.reserve1(), kBefore, "k never shrinks");
    }
}
