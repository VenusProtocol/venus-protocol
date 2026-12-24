/*
 * Shared setup for the specs that verify one market, `VBep20Harness` (the live `VBep20Delegate` code).
 *
 * Linked contracts (set in each conf):
 * - `underlying` is one of the token models in `helpers/TokenModels.sol`.
 * - `protocolShareReserve` is `ProtocolShareReserveModel`, which does nothing: the real `updateAssetsState` never
 *   calls the market (see helpers/ProtocolShareReserveModel.sol), so no call back is modelled.
 *
 * Summaries:
 * - Comptroller policy hooks (`*Allowed`) return any error code, read from a ghost so rules can name it. The
 *   `*Verify` hooks change nothing in this market. Sound for this market's storage: the hooks, the reward
 *   logic and Prime only read VToken views. The one Comptroller path that writes a VToken (`RewardFacet.sol:135`,
 *   `mintBehalf` inside `claimVenus`) is not reached from a hook. The Comptroller is verified in Steps 6 to 10.
 * - The rate model returns any borrow rate (ghost `borrowRateG`); `accrueInterest` itself enforces the cap
 *   (`VToken.sol:589`). The rate models are proved separately (Step 2, SP-32).
 * - The Access Control Manager answers from the ghost `aclAllowedG[caller]`, so access rules see both outcomes.
 *   The permission string is not modelled (CVL functions cannot take a string); `scripts/check_acl_strings.py`
 *   checks that each string names its own function.
 * - Any other unresolved call (another vToken, the treasury) changes no state the rules read. The only such
 *   calls are views on other markets and `seize` on another market, which cannot write this market or its
 *   underlying balance.
 */

using ProtocolShareReserveModel as psr;

methods {
    // Harness getters
    function accountTokensOf(address) external returns (uint256) envfree;
    function borrowPrincipalOf(address) external returns (uint256) envfree;
    function borrowInterestIndexOf(address) external returns (uint256) envfree;
    function notEntered() external returns (bool) envfree;
    function initialExchangeRate() external returns (uint256) envfree;
    function cashWithFlashLoan() external returns (uint256) envfree;
    function underlyingBalance() external returns (uint256) envfree;

    // Public storage and views
    function totalSupply() external returns (uint256) envfree;
    function totalBorrows() external returns (uint256) envfree;
    function totalReserves() external returns (uint256) envfree;
    function borrowIndex() external returns (uint256) envfree;
    function accrualBlockNumber() external returns (uint256) envfree;
    function reduceReservesBlockNumber() external returns (uint256) envfree;
    function reduceReservesBlockDelta() external returns (uint256) envfree;
    function internalCash() external returns (uint256) envfree;
    function flashLoanAmount() external returns (uint256) envfree;
    function underlying() external returns (address) envfree;
    function admin() external returns (address) envfree;
    function pendingAdmin() external returns (address) envfree;
    function comptroller() external returns (address) envfree;
    function interestRateModel() external returns (address) envfree;
    function accessControlManager() external returns (address) envfree;
    function reserveFactorMantissa() external returns (uint256) envfree;
    function protocolShareReserve() external returns (address) envfree;
    function isFlashLoanEnabled() external returns (bool) envfree;
    function flashLoanFeeMantissa() external returns (uint256) envfree;
    function flashLoanProtocolShareMantissa() external returns (uint256) envfree;
    function implementation() external returns (address) envfree;
    function balanceOf(address) external returns (uint256) envfree;
    function allowance(address, address) external returns (uint256) envfree;
    function getCash() external returns (uint256) envfree;
    function exchangeRateStored() external returns (uint256) envfree;
    function underlyingAllowanceTo(address) external returns (uint256) envfree;

    // Comptroller policy hooks: any error code, no effect on this market
    function _.mintAllowed(address, address account, uint256 amount) external => mintAllowedG(account, amount) expect uint256;
    function _.redeemAllowed(address, address account, uint256 tokens) external => redeemAllowedG(account, tokens) expect uint256;
    function _.borrowAllowed(address, address account, uint256 amount) external => borrowAllowedG(account, amount) expect uint256;
    function _.repayBorrowAllowed(address, address payer, address borrower, uint256 amount) external => repayAllowedG(payer, borrower, amount) expect uint256;
    function _.liquidateBorrowAllowed(address, address, address, address borrower, uint256 amount) external => liquidateAllowedG(borrower, amount) expect uint256;
    function _.seizeAllowed(address, address, address liquidator, address borrower, uint256 tokens) external => seizeAllowedG(liquidator, borrower, tokens) expect uint256;
    function _.transferAllowed(address, address src, address dst, uint256 tokens) external => transferAllowedG(src, dst, tokens) expect uint256;
    function _.mintVerify(address, address, uint256, uint256) external => NONDET;
    // `redeemVerify` only records its arguments: its zero-burn check is proved in ComptrollerPolicy.spec
    function _.redeemVerify(address, address, uint256 amount, uint256 tokens) external => redeemVerifyCVL(amount, tokens) expect void;
    function _.borrowVerify(address, address, uint256) external => NONDET;
    function _.repayBorrowVerify(address, address, address, uint256, uint256) external => NONDET;
    function _.liquidateBorrowVerify(address, address, address, address, uint256, uint256) external => NONDET;
    function _.seizeVerify(address, address, address, address, uint256) external => NONDET;
    function _.transferVerify(address, address, address, uint256) external => NONDET;
    function _.liquidateCalculateSeizeTokens(address, address, address, uint256) external => NONDET;
    function _.treasuryPercent() external => treasuryPercentCVL() expect uint256;
    function _.treasuryAddress() external => treasuryAddressG expect address;
    function _.isComptroller() external => NONDET;
    function _.approvedDelegates(address borrower, address delegate) external => approvedDelegateG(borrower, delegate) expect bool;

    // Rate model and access control
    function _.getBorrowRate(uint256 cash, uint256 borrows, uint256 reserves) external => borrowRateG(cash, borrows, reserves) expect uint256;
    function _.isInterestRateModel() external => NONDET;
    function _.isAllowedToCall(address caller, string) external => aclAllowedG(caller) expect bool;

    // ProtocolShareReserve is linked to helpers/ProtocolShareReserveModel.sol, which does nothing, so it needs no
    // summary here.

    // Calls to another market (the collateral market in a liquidation) change only that market's storage, never this
    // market or the token. Without these, the Prover's AUTO summary would wipe the token balances and ghosts.
    function _.accrueInterest() external => NONDET;
    function _.seize(address, address, uint256) external => NONDET;

    // Any other unknown call changes nothing (see the header)
    unresolved external in _._ => DISPATCH [] default NONDET;
}

/// Policy hook answers, keyed by the arguments that vary within one rule
persistent ghost mintAllowedG(address, uint256) returns uint256;

/// Last `redeemVerify` call: whether it ran, and its underlying amount and vToken amount
ghost bool redeemVerifyCalledG;
ghost uint256 redeemVerifyAmountG;
ghost uint256 redeemVerifyTokensG;

function redeemVerifyCVL(uint256 amount, uint256 tokens) {
    redeemVerifyCalledG = true;
    redeemVerifyAmountG = amount;
    redeemVerifyTokensG = tokens;
}
persistent ghost redeemAllowedG(address, uint256) returns uint256;
persistent ghost borrowAllowedG(address, uint256) returns uint256;
persistent ghost repayAllowedG(address, address, uint256) returns uint256;
persistent ghost seizeAllowedG(address, address, uint256) returns uint256;
persistent ghost transferAllowedG(address, address, uint256) returns uint256;
persistent ghost liquidateAllowedG(address, uint256) returns uint256;

/// Comptroller `treasuryPercent`; `_setTreasuryData` keeps it below 1e18 (`SetterFacet.sol:475`)
persistent ghost uint256 treasuryPercentG;

function treasuryPercentCVL() returns uint256 {
    return treasuryPercentG;
}

/// Comptroller `treasuryAddress`
persistent ghost address treasuryAddressG;

/// Rate model answer
persistent ghost borrowRateG(uint256, uint256, uint256) returns uint256;

/// Delegate approvals given through `Comptroller.updateDelegate`
persistent ghost approvedDelegateG(address, address) returns bool;

/// Access Control Manager answer per caller
persistent ghost aclAllowedG(address) returns bool;

/// Functions that hold the VToken's `nonReentrant` guard
definition isGuarded(method f) returns bool =
    f.selector == sig:transfer(address, uint256).selector ||
    f.selector == sig:transferFrom(address, address, uint256).selector ||
    f.selector == sig:totalBorrowsCurrent().selector ||
    f.selector == sig:borrowBalanceCurrent(address).selector ||
    f.selector == sig:seize(address, address, uint256).selector ||
    f.selector == sig:seizeFromCallback(address, address, uint256).selector ||
    f.selector == sig:_setReserveFactor(uint256).selector ||
    f.selector == sig:_reduceReserves(uint256).selector ||
    f.selector == sig:transferOutUnderlyingFlashLoan(address, uint256).selector ||
    f.selector == sig:transferInUnderlyingFlashLoan(address, uint256, uint256, uint256).selector ||
    f.selector == sig:exchangeRateCurrent().selector ||
    f.selector == sig:balanceOfUnderlying(address).selector ||
    f.selector == sig:flashLoanDebtPosition(address, uint256).selector ||
    f.selector == sig:mint(uint256).selector ||
    f.selector == sig:mintBehalf(address, uint256).selector ||
    f.selector == sig:redeem(uint256).selector ||
    f.selector == sig:redeemBehalf(address, uint256).selector ||
    f.selector == sig:redeemUnderlying(uint256).selector ||
    f.selector == sig:redeemUnderlyingBehalf(address, uint256).selector ||
    f.selector == sig:borrow(uint256).selector ||
    f.selector == sig:borrowBehalf(address, uint256).selector ||
    f.selector == sig:repayBorrow(uint256).selector ||
    f.selector == sig:repayBorrowBehalf(address, uint256).selector ||
    f.selector == sig:liquidateBorrow(address, uint256, address).selector ||
    f.selector == sig:_addReserves(uint256).selector;

/// The market is initialized: `initialize` set `borrowIndex` to 1e18 and it only grows (INV-2). An uninitialized
/// market is never listed, so the real Comptroller rejects every action on it; the hook summary cannot see that.
function requireInitialized() {
    require borrowIndex() >= 10^18;
}
