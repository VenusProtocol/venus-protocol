import "OracleSummaries.spec";

/*
 * Shared setup for the Comptroller specs (Steps 6, 7, 9, 10, 15). `currentContract` is ComptrollerHarness: every
 * facet in one contract, so a facet call is a direct call and the Diamond fallback is never needed.
 *
 * External calls and why each summary is safe (plan section 9: at least as permissive as the code):
 * - Access Control Manager: `isAllowedToCall(caller, sig)` is an arbitrary yes or no per caller. The string is not
 *   modelled (CVL functions cannot take a string), so a wrong string in the code is not caught here;
 *   `scripts/check_acl_strings.py` checks every string against its function signature.
 * - VToken views (balances, indexes, snapshots, `underlying`, `comptroller`, `isVToken`): any value; a view cannot
 *   write Comptroller storage.
 * - VToken flash loan calls, `mintBehalf`, Prime, the VAI vault and the flash loan receiver: NONDET, so they do not
 *   call back into the Comptroller. Every Comptroller function they could call back into is checked as a direct
 *   call by the parametric rules, and the fields these specs track are written only by admin-gated setters.
 *   The flash loan receiver call back is modelled separately in Step 15.
 * - ComptrollerLens and VAIController math: any value. `getHypotheticalAccountLiquidity` and `getAccountSnapshot`
 *   answer from ghosts keyed by their arguments, so a rule can name the value the code saw. Two calls with the same
 *   arguments in one rule get the same answer, so a rule must not compare two such calls across a change of the
 *   state they read (the Lens result is proved separately in Step 8).
 * - Token balances: a ghost per token and account. A `transfer` from the Comptroller moves the ghost balance and
 *   records the amount and recipient; a transfer larger than the balance is not modelled (the real token reverts and
 *   so does the whole call, so no successful run is lost). `approve`, `transferFrom`, `allowance`: NONDET.
 */

methods {
    function _.isAllowedToCall(address caller, string) external => aclAllowedG(caller) expect bool;

    // VToken views
    function _.borrowIndex() external => NONDET;
    function _.borrowBalanceStored(address account) external => borrowBalanceG(calledContract, account) expect uint256;
    function _.balanceOf(address account) external => tokenBalanceG[calledContract][account] expect uint256;
    function _.totalSupply() external => vTotalSupplyG(calledContract) expect uint256;
    function _.totalBorrows() external => vTotalBorrowsG(calledContract) expect uint256;
    function _.exchangeRateStored() external => vExchangeRateG(calledContract) expect uint256;
    function _.getAccountSnapshot(address account) external => snapshotCVL(calledContract, account) expect (uint256, uint256, uint256, uint256);
    function _.underlying() external => NONDET;
    function _.comptroller() external => vComptrollerG(calledContract) expect address;
    function _.isVToken() external => NONDET;
    function _.isFlashLoanEnabled() external => NONDET;

    // VToken `mintBehalf` (XVS claimed as collateral)
    function _.mintBehalf(address, uint256) external => NONDET;

    // Prime, VAI vault, Unitroller
    function _.accrueInterestAndUpdateScore(address, address) external => NONDET;
    function _.updatePendingRewards() external => NONDET;
    function _.admin() external => NONDET;
    function _._acceptImplementation() external => NONDET;

    // ComptrollerLens and VAIController math, checked in ComptrollerLens.spec and VAIMintable.spec
    function _.liquidateCalculateSeizeTokens(address, address, address, uint256) external => NONDET;
    function _.liquidateCalculateSeizeTokens(address, address, address, address, uint256) external => NONDET;
    function _.liquidateVAICalculateSeizeTokens(address, address, uint256) external => NONDET;
    function _.getHypotheticalAccountLiquidity(address, address account, address vTokenModify, uint256 redeemTokens, uint256 borrowAmount, uint8 weight) external =>
        liquidityCVL(account, vTokenModify, redeemTokens, borrowAmount, weight) expect (uint256, uint256, uint256);
    function _.getVAIRepayAmount(address account) external => vaiRepayG(account) expect uint256;

    // Token balances (XVS and vToken balances), and XVS transfers out of the Comptroller
    function _.transfer(address to, uint256 amount) external => tokenTransferCVL(calledContract, to, amount) expect bool;
    function _.transferFrom(address, address, uint256) external => NONDET;
    function _.approve(address, uint256) external => NONDET;
    function _.allowance(address, address) external => NONDET;

    // Envfree getters
    function admin() external returns (address) envfree;
    function treasuryGuardian() external returns (address) envfree;
    function vaiController() external returns (address) envfree;
    function lastPoolId() external returns (uint96) envfree;
    function closeFactorMantissa() external returns (uint256) envfree;
    function marketListed(uint96, address) external returns (bool) envfree;
    function marketCF(uint96, address) external returns (uint256) envfree;
    function marketLT(uint96, address) external returns (uint256) envfree;
    function marketLI(uint96, address) external returns (uint256) envfree;
    function marketBorrowAllowed(uint96, address) external returns (bool) envfree;
    function membership(address, address) external returns (bool) envfree;
    function poolMembership(uint96, address, address) external returns (bool) envfree;
    function assetsLength(address) external returns (uint256) envfree;
    function assetAt(address, uint256) external returns (address) envfree;
    function poolActive(uint96) external returns (bool) envfree;
    function poolFallback(uint96) external returns (bool) envfree;
    function liquidationParams(uint96, address) external returns (uint256, uint256, uint256) envfree;
    function userPoolId(address) external returns (uint96) envfree;
    function mintedVAIs(address) external returns (uint256) envfree;
    function approvedDelegates(address, address) external returns (bool) envfree;
    function protocolPaused() external returns (bool) envfree;
    function flashLoanPaused() external returns (bool) envfree;
    function mintVAIGuardianPaused() external returns (bool) envfree;
    function repayVAIGuardianPaused() external returns (bool) envfree;
    function getXVSAddress() external returns (address) envfree;
    function getXVSVTokenAddress() external returns (address) envfree optional;
    function venusAccrued(address) external returns (uint256) envfree;
    function venusSupplierIndex(address, address) external returns (uint256) envfree;
    function venusBorrowerIndex(address, address) external returns (uint256) envfree;
    function venusSupplySpeeds(address) external returns (uint256) envfree;
    function venusBorrowSpeeds(address) external returns (uint256) envfree;
    function vaiVaultAddress() external returns (address) envfree;
    function releaseStartBlock() external returns (uint256) envfree;
    function minReleaseAmount() external returns (uint256) envfree;
    function venusVAIVaultRate() external returns (uint256) envfree;
    function supplyIndex(address) external returns (uint256) envfree;
    function borrowIndexOf(address) external returns (uint256) envfree;
    function supplyStateBlock(address) external returns (uint32) envfree;
    function actionPausedFlag(address, uint256) external returns (bool) envfree;
    function checkProtocolPause() external envfree;
    function checkActionPause(address, uint8) external envfree;
    function ensureListedMarket(uint96, address) external envfree;
    function supplyCaps(address) external returns (uint256) envfree;
    function borrowCaps(address) external returns (uint256) envfree;
    function liquidatorContract() external returns (address) envfree;
    function isForcedLiquidationEnabled(address) external returns (bool) envfree;
    function isForcedLiquidationEnabledForUser(address, address) external returns (bool) envfree;
}

persistent ghost aclAllowedG(address) returns bool;

/// Lens answer: (error, liquidity, shortfall) per account, modified market, redeem, borrow and weighting
persistent ghost lensErrG(address, address, uint256, uint256, uint8) returns uint256;
persistent ghost lensLiquidityG(address, address, uint256, uint256, uint8) returns uint256;
persistent ghost lensShortfallG(address, address, uint256, uint256, uint8) returns uint256;

function liquidityCVL(address account, address vTokenModify, uint256 redeemTokens, uint256 borrowAmount, uint8 weight)
    returns (uint256, uint256, uint256)
{
    return (
        lensErrG(account, vTokenModify, redeemTokens, borrowAmount, weight),
        lensLiquidityG(account, vTokenModify, redeemTokens, borrowAmount, weight),
        lensShortfallG(account, vTokenModify, redeemTokens, borrowAmount, weight)
    );
}

/// VToken views per market (fixed within a rule; see the note on two calls above)
persistent ghost vTotalSupplyG(address) returns uint256;
persistent ghost vTotalBorrowsG(address) returns uint256;
persistent ghost vExchangeRateG(address) returns uint256;
persistent ghost vComptrollerG(address) returns address;
/// VAI debt per account, as VAIController reports it
persistent ghost vaiRepayG(address) returns uint256;

/// Token balances, and what the Comptroller sent, per token and recipient (reset by each rule that reads them)
ghost mapping(address => mapping(address => uint256)) tokenBalanceG;
ghost mapping(address => mapping(address => mathint)) sentG;
ghost mapping(address => mathint) sentTotalG;

function tokenTransferCVL(address token, address to, uint256 amount) returns bool {
    require tokenBalanceG[token][currentContract] >= amount;
    tokenBalanceG[token][currentContract] = assert_uint256(tokenBalanceG[token][currentContract] - amount);
    tokenBalanceG[token][to] = require_uint256(tokenBalanceG[token][to] + amount);
    sentG[token][to] = sentG[token][to] + amount;
    sentTotalG[token] = sentTotalG[token] + amount;
    return true;
}

/// VToken stored borrow balance per market and account
persistent ghost borrowBalanceG(address, address) returns uint256;

/// VToken snapshot: (error, vToken balance, borrow balance, exchange rate) per market and account
persistent ghost snapErrG(address, address) returns uint256;
persistent ghost snapTokensG(address, address) returns uint256;
persistent ghost snapBorrowG(address, address) returns uint256;
persistent ghost snapRateG(address, address) returns uint256;

function snapshotCVL(address vToken, address account) returns (uint256, uint256, uint256, uint256) {
    return (snapErrG(vToken, account), snapTokensG(vToken, account), snapBorrowG(vToken, account), snapRateG(vToken, account));
}

/// The Diamond fallback is not code of the harness: every facet function is already a direct method here.
definition notFallback(method f) returns bool = !f.isFallback;
