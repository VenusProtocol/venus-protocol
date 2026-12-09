// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

/// @notice Stand-in implementation for `VBep20Delegator` (plan SP-33). Each function returns a value derived from
///         its selector and its decoded arguments, so a wrapper that forwards a wrong selector, a wrong argument or a
///         changed result gives a different value, and a selector this contract does not declare reverts (no
///         fallback). It writes no storage, so running it by `delegatecall` in the delegator changes nothing.
contract EchoDelegate {
    /// @dev Hashes the function's own selector, its decoded arguments (up to 3, as words) and the output index:
    ///      a fixed-size input built from values the Prover tracks exactly
    function _echo(bytes4 sel, uint256 w1, uint256 w2, uint256 w3, uint256 i) internal pure returns (uint256) {
        return uint256(keccak256(abi.encode(sel, w1, w2, w3, i)));
    }

    function mint(uint256 a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate.mint.selector, a0, 0, 0, 0);
    }

    function mintBehalf(address a0, uint256 a1) external pure returns (uint256) {
        (a0, a1);
        return _echo(EchoDelegate.mintBehalf.selector, uint256(uint160(a0)), a1, 0, 0);
    }

    function redeem(uint256 a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate.redeem.selector, a0, 0, 0, 0);
    }

    function redeemUnderlying(uint256 a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate.redeemUnderlying.selector, a0, 0, 0, 0);
    }

    function borrow(uint256 a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate.borrow.selector, a0, 0, 0, 0);
    }

    function repayBorrow(uint256 a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate.repayBorrow.selector, a0, 0, 0, 0);
    }

    function repayBorrowBehalf(address a0, uint256 a1) external pure returns (uint256) {
        (a0, a1);
        return _echo(EchoDelegate.repayBorrowBehalf.selector, uint256(uint160(a0)), a1, 0, 0);
    }

    function liquidateBorrow(address a0, uint256 a1, address a2) external pure returns (uint256) {
        (a0, a1, a2);
        return _echo(EchoDelegate.liquidateBorrow.selector, uint256(uint160(a0)), a1, uint256(uint160(a2)), 0);
    }

    function transfer(address a0, uint256 a1) external pure returns (bool) {
        (a0, a1);
        return _echo(EchoDelegate.transfer.selector, uint256(uint160(a0)), a1, 0, 0) % 2 == 1;
    }

    function transferFrom(address a0, address a1, uint256 a2) external pure returns (bool) {
        (a0, a1, a2);
        return _echo(EchoDelegate.transferFrom.selector, uint256(uint160(a0)), uint256(uint160(a1)), a2, 0) % 2 == 1;
    }

    function approve(address a0, uint256 a1) external pure returns (bool) {
        (a0, a1);
        return _echo(EchoDelegate.approve.selector, uint256(uint160(a0)), a1, 0, 0) % 2 == 1;
    }

    function balanceOfUnderlying(address a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate.balanceOfUnderlying.selector, uint256(uint160(a0)), 0, 0, 0);
    }

    function totalBorrowsCurrent() external pure returns (uint256) {
        return _echo(EchoDelegate.totalBorrowsCurrent.selector, 0, 0, 0, 0);
    }

    function borrowBalanceCurrent(address a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate.borrowBalanceCurrent.selector, uint256(uint160(a0)), 0, 0, 0);
    }

    function seize(address a0, address a1, uint256 a2) external pure returns (uint256) {
        (a0, a1, a2);
        return _echo(EchoDelegate.seize.selector, uint256(uint160(a0)), uint256(uint160(a1)), a2, 0);
    }

    function _setPendingAdmin(address a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate._setPendingAdmin.selector, uint256(uint160(a0)), 0, 0, 0);
    }

    function _setReserveFactor(uint256 a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate._setReserveFactor.selector, a0, 0, 0, 0);
    }

    function _acceptAdmin() external pure returns (uint256) {
        return _echo(EchoDelegate._acceptAdmin.selector, 0, 0, 0, 0);
    }

    function _addReserves(uint256 a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate._addReserves.selector, a0, 0, 0, 0);
    }

    function _reduceReserves(uint256 a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate._reduceReserves.selector, a0, 0, 0, 0);
    }

    function getCash() external pure returns (uint256) {
        return _echo(EchoDelegate.getCash.selector, 0, 0, 0, 0);
    }

    function allowance(address a0, address a1) external pure returns (uint256) {
        (a0, a1);
        return _echo(EchoDelegate.allowance.selector, uint256(uint160(a0)), uint256(uint160(a1)), 0, 0);
    }

    function balanceOf(address a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate.balanceOf.selector, uint256(uint160(a0)), 0, 0, 0);
    }

    function getAccountSnapshot(address a0) external pure returns (uint256, uint256, uint256, uint256) {
        (a0);
        return (
            _echo(EchoDelegate.getAccountSnapshot.selector, uint256(uint160(a0)), 0, 0, 0),
            _echo(EchoDelegate.getAccountSnapshot.selector, uint256(uint160(a0)), 0, 0, 1),
            _echo(EchoDelegate.getAccountSnapshot.selector, uint256(uint160(a0)), 0, 0, 2),
            _echo(EchoDelegate.getAccountSnapshot.selector, uint256(uint160(a0)), 0, 0, 3)
        );
    }

    function borrowRatePerBlock() external pure returns (uint256) {
        return _echo(EchoDelegate.borrowRatePerBlock.selector, 0, 0, 0, 0);
    }

    function supplyRatePerBlock() external pure returns (uint256) {
        return _echo(EchoDelegate.supplyRatePerBlock.selector, 0, 0, 0, 0);
    }

    function exchangeRateCurrent() external pure returns (uint256) {
        return _echo(EchoDelegate.exchangeRateCurrent.selector, 0, 0, 0, 0);
    }

    function accrueInterest() external pure returns (uint256) {
        return _echo(EchoDelegate.accrueInterest.selector, 0, 0, 0, 0);
    }

    function _setComptroller(address a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate._setComptroller.selector, uint256(uint160(a0)), 0, 0, 0);
    }

    function _setInterestRateModel(address a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate._setInterestRateModel.selector, uint256(uint160(a0)), 0, 0, 0);
    }

    function borrowBalanceStored(address a0) external pure returns (uint256) {
        (a0);
        return _echo(EchoDelegate.borrowBalanceStored.selector, uint256(uint160(a0)), 0, 0, 0);
    }

    function exchangeRateStored() external pure returns (uint256) {
        return _echo(EchoDelegate.exchangeRateStored.selector, 0, 0, 0, 0);
    }

    /// @dev Called by `_setImplementation`; writes nothing
    function _becomeImplementation(bytes calldata) external view {}

    /// @dev Called by `_setImplementation`; writes nothing
    function _resignImplementation() external view {}
}
