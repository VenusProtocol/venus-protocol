// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

/// @notice Stand-ins for the two rate models behind a `CheckpointView`. `rate` and `fails` start symbolic, so each
///         source may return any rate or revert.
contract RateSourceA {
    uint256 public rate;
    bool public fails;

    function getBorrowRate(uint256, uint256, uint256) external view returns (uint256) {
        require(!fails);
        return rate;
    }
}

contract RateSourceB {
    uint256 public rate;
    bool public fails;

    function getBorrowRate(uint256, uint256, uint256) external view returns (uint256) {
        require(!fails);
        return rate;
    }
}

/// @notice Calls a rate model the way `VToken.accrueInterest` does, so the spec reaches `CheckpointView`'s fallback.
///         `model` is linked to the `CheckpointView` in the conf, so the Prover resolves the call target.
contract RateCaller {
    address public model;

    function borrowRate(uint256 cash, uint256 borrows, uint256 reserves) external view returns (uint256) {
        return RateSourceA(model).getBorrowRate(cash, borrows, reserves);
    }
}
