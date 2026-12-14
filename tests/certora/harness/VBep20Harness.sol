// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { IERC20 } from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import { VBep20Delegate } from "../../../contracts/Tokens/VTokens/VBep20Delegate.sol";

/// @notice The live market implementation (`VBep20Delegate`) with one-field getters for the Certora specs.
///         Adds no logic: every getter reads storage the specs cannot reach through the public ABI.
contract VBep20Harness is VBep20Delegate {
    function accountTokensOf(address account) external view returns (uint256) {
        return accountTokens[account];
    }

    function borrowPrincipalOf(address account) external view returns (uint256) {
        return accountBorrows[account].principal;
    }

    function borrowInterestIndexOf(address account) external view returns (uint256) {
        return accountBorrows[account].interestIndex;
    }

    function notEntered() external view returns (bool) {
        return _notEntered;
    }

    function initialExchangeRate() external view returns (uint256) {
        return initialExchangeRateMantissa;
    }

    /// @dev Cash the exchange rate reads: `internalCash` plus any running flash loan
    function cashWithFlashLoan() external view returns (uint256) {
        return _getCashPriorWithFlashLoan();
    }

    /// @dev The market's real balance of its underlying
    function underlyingBalance() external view returns (uint256) {
        return IERC20(underlying).balanceOf(address(this));
    }

    /// @dev Allowance the market gave `spender` on its underlying
    function underlyingAllowanceTo(address spender) external view returns (uint256) {
        return IERC20(underlying).allowance(address(this), spender);
    }

    /// @dev Same as `accrueInterest`, under another selector. Not called by the current ProtocolShareReserve model;
    ///      parametric rules still run it, which only adds behaviour to what they check.
    function accrueInterestFromCallback() external returns (uint256) {
        return accrueInterest();
    }

    /// @dev Same body as `seize` (VToken.sol:148), under another selector. Not called by the current
    ///      ProtocolShareReserve model; parametric rules still run it, which only adds behaviour to what they check.
    function seizeFromCallback(
        address liquidator,
        address borrower,
        uint256 seizeTokens
    ) external nonReentrant returns (uint256) {
        return seizeInternal(msg.sender, liquidator, borrower, seizeTokens);
    }
}
