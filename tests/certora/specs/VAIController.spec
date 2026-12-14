import "OracleSummaries.spec";

/*
 * Step 13: VAIController. SP-27, SP-28, SP-29, INV-18, SP-20. INV-17 (the Comptroller side of `setMintedVAIOf`)
 * is in ComptrollerRisk.spec; VAI.sol wards are in VAI.spec; VAIUnitroller INV-22 is in VAIUnitroller.spec.
 *
 * Summaries and why each is safe:
 * - Comptroller: `mintedVAIs` and `setMintedVAIOf` read and write one ghost per account (the Comptroller side is
 *   proved in ComptrollerRisk.spec); `userPoolId`, `protocolPaused`, `liquidateBorrowAllowed` and
 *   `liquidateVAICalculateSeizeTokens` answer from ghosts; the oracle getters, `getAssetsIn` and
 *   `liquidateBorrowVerify` are NONDET. None of them calls back (VAIController is nonReentrant).
 * - `getMintableVAI` (a view over every entered market): any value per minter; its math is checked in VAIMintable.spec.
 * - VAI token: balances and total supply are ghosts; `mint`, `burn` and `transferFrom` move exactly the amount, and
 *   `burn` or `transferFrom` above the balance is not modelled (the real token reverts the whole call).
 * - Collateral vToken: `accrueInterest` NONDET; `accrualBlockNumber`, `balanceOf` from ghosts; `seize` records its
 *   arguments and returns a ghost error code.
 * - Rule setup: `accrualBlock() == block.number` stands for a call to `accrueVAIInterest` just before the action
 *   (as in the VToken specs); it covers every state where the index is already current.
 */

methods {
    function VAIController.getMintableVAI(address minter) internal returns (uint256, uint256) => mintableCVL(minter);

    function _.mintedVAIs(address a) external => mintedG[a] expect uint256;
    function _.setMintedVAIOf(address a, uint256 amount) external => setMintedCVL(a, amount) expect uint256;
    function _.userPoolId(address a) external => poolIdG(a) expect uint96;
    function _.protocolPaused() external => pausedG expect bool;
    function _.oracle() external => NONDET;
    function _.deviationBoundedOracle() external => NONDET;
    function _.getAssetsIn(address) external => NONDET;
    function _.liquidateBorrowAllowed(address, address, address, address borrower, uint256 amount) external => liqAllowedG(borrower, amount) expect uint256;
    function _.liquidateVAICalculateSeizeTokens(address coll, uint256 amount) external => seizeCalcCVL(coll, amount) expect (uint256, uint256);
    function _.liquidateBorrowVerify(address, address, address, address, uint256, uint256) external => NONDET;

    function _.totalSupply() external => supplyG[calledContract] expect uint256;
    function _.balanceOf(address a) external => balG[calledContract][a] expect uint256;
    function _.mint(address usr, uint256 wad) external => mintCVL(calledContract, usr, wad) expect void;
    function _.burn(address usr, uint256 wad) external => burnCVL(calledContract, usr, wad) expect void;
    function _.transferFrom(address src, address dst, uint256 wad) external => moveCVL(calledContract, src, dst, wad) expect bool;

    function _.accrueInterest() external => NONDET;
    function _.accrualBlockNumber() external => collAccrualG(calledContract) expect uint256;
    function _.seize(address liquidator, address borrower, uint256 tokens) external => seizeCVL(calledContract, liquidator, borrower, tokens) expect uint256;
    function _.isAllowedToCall(address caller, string) external => aclAllowedG(caller) expect bool;
    function _.admin() external => NONDET;
    function _._acceptImplementation() external => NONDET;

    function admin() external returns (address) envfree;
    function treasuryGuardian() external returns (address) envfree;
    function treasuryAddress() external returns (address) envfree;
    function treasuryPercent() external returns (uint256) envfree;
    function receiver() external returns (address) envfree;
    function mintCap() external returns (uint256) envfree;
    function vaiMintIndex() external returns (uint256) envfree;
    function pastVAIInterest(address) external returns (uint256) envfree;
    function comptroller() external returns (address) envfree;
    function getVAIAddress() external returns (address) envfree;
    function accrualBlock() external returns (uint256) envfree;
    function storedMinterIndex(address) external returns (uint256) envfree;
    function notEntered() external returns (bool) envfree;
}

persistent ghost aclAllowedG(address) returns bool;
persistent ghost poolIdG(address) returns uint96;
persistent ghost bool pausedG;
persistent ghost liqAllowedG(address, uint256) returns uint256;
persistent ghost seizeErrG(address, uint256) returns uint256;
persistent ghost seizeTokensG(address, uint256) returns uint256;
persistent ghost collAccrualG(address) returns uint256;
persistent ghost mintableErrG(address) returns uint256;
persistent ghost mintableG(address) returns uint256;
persistent ghost seizeRetG(address) returns uint256;

ghost mapping(address => uint256) mintedG;
ghost mapping(address => uint256) supplyG;
ghost mapping(address => mapping(address => uint256)) balG;

/// Last seize call: collateral market, liquidator, borrower, tokens
ghost bool seizedG;
ghost address seizedMarketG;
ghost address seizedLiquidatorG;
ghost address seizedBorrowerG;
ghost uint256 seizedTokensG;

function mintableCVL(address minter) returns (uint256, uint256) {
    return (mintableErrG(minter), mintableG(minter));
}

function setMintedCVL(address a, uint256 amount) returns uint256 {
    mintedG[a] = amount;
    return 0;
}

function seizeCalcCVL(address coll, uint256 amount) returns (uint256, uint256) {
    return (seizeErrG(coll, amount), seizeTokensG(coll, amount));
}

function mintCVL(address token, address usr, uint256 wad) {
    supplyG[token] = require_uint256(supplyG[token] + wad);
    balG[token][usr] = require_uint256(balG[token][usr] + wad);
}

function burnCVL(address token, address usr, uint256 wad) {
    require balG[token][usr] >= wad && supplyG[token] >= wad;
    balG[token][usr] = assert_uint256(balG[token][usr] - wad);
    supplyG[token] = assert_uint256(supplyG[token] - wad);
}

function moveCVL(address token, address src, address dst, uint256 wad) returns bool {
    require balG[token][src] >= wad;
    balG[token][src] = assert_uint256(balG[token][src] - wad);
    balG[token][dst] = require_uint256(balG[token][dst] + wad);
    return true;
}

function seizeCVL(address market, address liquidator, address borrower, uint256 tokens) returns uint256 {
    seizedG = true;
    seizedMarketG = market;
    seizedLiquidatorG = liquidator;
    seizedBorrowerG = borrower;
    seizedTokensG = tokens;
    return seizeRetG(market);
}

/* ---------- INV-18 ---------- */

/// INV-18: `vaiMintIndex` never decreases and `accrualBlockNumber` only moves forward
/// `initialize` is left out: it runs once, only while `vaiMintIndex` is 0, before any accrual
rule mintIndexAndAccrualMonotonic(env e, method f, calldataarg args) filtered {
    f -> !f.isView && f.selector != sig:initialize().selector
} {
    uint256 index0 = vaiMintIndex();
    uint256 block0 = accrualBlock();
    f(e, args);
    assert vaiMintIndex() >= index0;
    assert accrualBlock() >= block0;
}

rule mintIndexSatisfy(env e) {
    uint256 index0 = vaiMintIndex();
    accrueVAIInterest(e);
    satisfy vaiMintIndex() > index0;
}

/* ---------- SP-27 ---------- */

/// SP-27: a mint needs the Core pool and at most the mintable amount; supply stays within `mintCap`; the debt
/// grows by exactly the amount; the minter's index becomes `vaiMintIndex`; the fee is taken from what the minter
/// receives and not added to the debt
rule mintVAIBounded(env e, uint256 amount) {
    address vai = getVAIAddress();
    address minter = e.msg.sender;
    address treasury = treasuryAddress();
    require comptroller() != 0;
    require accrualBlock() == e.block.number;
    require minter != treasury;
    uint256 repay0 = getVAIRepayAmount(e, minter);
    uint256 bal0 = balG[vai][minter];
    uint256 percent = treasuryPercent();
    mintVAI(e, amount);
    assert poolIdG(minter) == 0;
    assert mintableErrG(minter) == 0 && amount <= mintableG(minter);
    assert supplyG[vai] <= mintCap();
    assert to_mathint(getVAIRepayAmount(e, minter)) == repay0 + amount;
    assert storedMinterIndex(minter) == vaiMintIndex();
    assert to_mathint(balG[vai][minter]) == bal0 + amount - (percent == 0 ? 0 : (amount * percent) / 10^18);
}

rule mintVAISatisfy(env e, uint256 amount) {
    require comptroller() != 0;
    mintVAI(e, amount);
    satisfy amount > 0;
}

/* ---------- SP-28 ---------- */

/// SP-28: repaying at least the whole debt charges exactly `getVAIRepayAmount` and clears the debt; a partial repay
/// charges at most the amount, never raises `mintedVAIs` or `pastVAIInterest`, and lowers the debt by at most the
/// charge plus 2 wei
/// Shared setup for the three SP-28 rules (split from one rule so each gets its own solver budget)
function repaySetup(env e, address borrower) {
    require comptroller() != 0;
    // Safe: interest already accrued this block, so `repayVAIBehalf` sees the same debt as `getVAIRepayAmount`
    require accrualBlock() == e.block.number;
    // Measurement only: the interest part is sent to `receiver`, so a payer that is the receiver gets it back and
    // the charge cannot be read off its balance. That case is left out, not proved.
    require e.msg.sender != receiver();
}

/// SP-28: a repay of at least the debt charges exactly the debt and clears it
rule repayVAIFullClearsDebt(env e, address borrower, uint256 amount) {
    address vai = getVAIAddress();
    repaySetup(e, borrower);
    uint256 debt0 = getVAIRepayAmount(e, borrower);
    uint256 bal0 = balG[vai][e.msg.sender];
    require amount >= debt0;
    repayVAIBehalf(e, borrower, amount);
    assert to_mathint(bal0 - balG[vai][e.msg.sender]) == to_mathint(debt0);
    assert mintedG[borrower] == 0 && pastVAIInterest(borrower) == 0;
}

/// SP-28: a partial repay charges at most the amount and never raises principal or past interest
rule repayVAIPartialBounded(env e, address borrower, uint256 amount) {
    address vai = getVAIAddress();
    repaySetup(e, borrower);
    uint256 debt0 = getVAIRepayAmount(e, borrower);
    uint256 minted0 = mintedG[borrower];
    uint256 past0 = pastVAIInterest(borrower);
    uint256 bal0 = balG[vai][e.msg.sender];
    require amount < debt0;
    repayVAIBehalf(e, borrower, amount);
    assert bal0 - balG[vai][e.msg.sender] <= to_mathint(amount);
    assert mintedG[borrower] <= minted0 && pastVAIInterest(borrower) <= past0;
}

/*
 * SP-28, partial repay lowers the debt by the charge up to 2 wei. Proved in three parts, because the one-rule form
 * times out on the nested multiply and divide:
 * 1. `repayVAIAppliesComputedParts`: a repay charges, burns and lowers the debt by exactly the parts
 *    `getVAICalculateRepayAmount` returns, and leaves both interest indexes alone.
 * 2. `vaiRepayAmountFormula`: the debt is minted + delta * (minted - past) / 1e18, where delta is
 *    `vaiMintIndex` minus the minter's index.
 * 3. `repayVAIPartialDebtArithmetic`: with those formulas, the debt drop is at most the charge plus 2.
 */
rule repayVAIAppliesComputedParts(env e, address borrower, uint256 amount) {
    address vai = getVAIAddress();
    repaySetup(e, borrower);
    uint256 burnPart; uint256 currentPart; uint256 pastPart;
    burnPart, currentPart, pastPart = getVAICalculateRepayAmount(e, borrower, amount);
    uint256 minted0 = mintedG[borrower];
    uint256 past0 = pastVAIInterest(borrower);
    uint256 bal0 = balG[vai][e.msg.sender];
    uint256 index0 = getVAIMinterInterestIndex(e, borrower);
    uint256 mintIndex0 = vaiMintIndex();
    repayVAIBehalf(e, borrower, amount);
    assert bal0 - balG[vai][e.msg.sender] == burnPart + currentPart;
    assert mintedG[borrower] == minted0 - burnPart - pastPart;
    assert pastVAIInterest(borrower) == past0 - pastPart;
    assert getVAIMinterInterestIndex(e, borrower) == index0 && vaiMintIndex() == mintIndex0;
}

rule vaiRepayAmountFormula(env e, address borrower) {
    mathint minted = mintedG[borrower];
    mathint past = pastVAIInterest(borrower);
    mathint delta = vaiMintIndex() - getVAIMinterInterestIndex(e, borrower);
    assert getVAIRepayAmount(e, borrower) == minted + delta * (minted - past) / 10^18;
}

rule vaiRepayAmountFormulaSatisfy(env e, address borrower) {
    satisfy getVAIRepayAmount(e, borrower) > mintedG[borrower];
}

/// No contract call: `M` minted, `P` past interest, `dl` index delta, `a` repay amount, all as the contract sees
/// them; `/` on non-negative mathint is the contract's rounding-down division.
rule repayVAIPartialDebtArithmetic(mathint M, mathint P, mathint dl, mathint a) {
    // Safe: the contract holds each as a uint256 and `getVAIRepayAmount` requires minted >= past
    require 0 <= P && P <= M && M <= max_uint256 && 0 <= dl && dl <= max_uint256;
    mathint E = 10^18;
    mathint X = M - P;
    mathint T = M + dl * X / E;
    // Safe: the partial branch of `getVAICalculateRepayAmount`, the case this property is about
    require 0 <= a && a < T;
    mathint d = a * E / T;
    mathint burnPart = X * d / E;
    mathint currentPart = (P + T - M) * d / E;
    mathint pastPart = P * d / E;
    // After the repay (part 1): minted M - burn - pastPart, past P - pastPart, same delta
    mathint T2 = (M - burnPart - pastPart) + dl * (X - burnPart) / E;
    assert T - T2 <= burnPart + currentPart + 2;
}

rule repayVAIPartialDebtArithmeticSatisfy(mathint M, mathint P, mathint dl, mathint a) {
    require 0 <= P && P <= M && 0 <= dl && 0 <= a;
    mathint T = M + dl * (M - P) / 10^18;
    require a < T;
    satisfy dl > 0 && a > 0 && P > 0;
}

rule repayVAISatisfy(env e, address borrower, uint256 amount) {
    require comptroller() != 0;
    uint256 minted0 = mintedG[borrower];
    repayVAIBehalf(e, borrower, amount);
    satisfy mintedG[borrower] < minted0;
}

/* ---------- SP-29 ---------- */

/// SP-29: a VAI liquidation needs the Comptroller's approval (SP-6, SP-7 there), a fresh collateral market, a
/// liquidator other than the borrower, and a repay amount other than 0 and the maximum; collateral moves only
/// through `seize`, for exactly the tokens the Comptroller computes from the amount actually repaid, and only when
/// the borrower holds that many
rule liquidateVAIChecks(env e, address borrower, uint256 amount, address collateral) {
    require comptroller() != 0;
    require !seizedG;
    uint256 err; uint256 actual;
    err, actual = liquidateVAI(e, borrower, amount, collateral);
    bool done = err == 0 && seizedG;
    assert done => liqAllowedG(borrower, amount) == 0;
    assert done => collAccrualG(collateral) == e.block.number;
    assert done => borrower != e.msg.sender && amount != 0 && amount != max_uint256;
    assert done => seizedMarketG == collateral && seizedLiquidatorG == e.msg.sender && seizedBorrowerG == borrower;
    assert done => seizedTokensG == seizeTokensG(collateral, actual) && balG[collateral][borrower] >= seizedTokensG;
    assert err == 0 && actual > 0 => seizedG;
}

rule liquidateVAISatisfy(env e, address borrower, uint256 amount, address collateral) {
    require comptroller() != 0;
    require !seizedG;
    uint256 err; uint256 actual;
    err, actual = liquidateVAI(e, borrower, amount, collateral);
    satisfy err == 0 && seizedG;
}

/* ---------- item 7: SP-20 ---------- */

definition isAclAdmin(method f) returns bool =
    f.selector == sig:setBaseRate(uint256).selector ||
    f.selector == sig:setFloatRate(uint256).selector ||
    f.selector == sig:setMintCap(uint256).selector ||
    f.selector == sig:toggleOnlyPrimeHolderMint().selector;

definition isOwnerAdmin(method f) returns bool =
    f.selector == sig:setReceiver(address).selector ||
    f.selector == sig:setPrimeToken(address).selector ||
    f.selector == sig:setVAIToken(address).selector ||
    f.selector == sig:_setComptroller(address).selector ||
    f.selector == sig:setAccessControl(address).selector;

rule vaiAdminRejectsUnauthorized(env e, method f, calldataarg args) filtered {
    f -> isAclAdmin(f) || isOwnerAdmin(f) || f.selector == sig:_setTreasuryData(address, address, uint256).selector
} {
    bool authorized =
        (isAclAdmin(f) && aclAllowedG(e.msg.sender)) ||
        (isOwnerAdmin(f) && e.msg.sender == admin()) ||
        (f.selector == sig:_setTreasuryData(address, address, uint256).selector &&
            (e.msg.sender == admin() || e.msg.sender == treasuryGuardian()));
    storage before = lastStorage;
    f@withrevert(e, args);
    assert !authorized => lastReverted || lastStorage[currentContract] == before[currentContract];
}

rule vaiAdminSatisfy(env e, method f, calldataarg args) filtered {
    f -> isAclAdmin(f) || isOwnerAdmin(f) || f.selector == sig:_setTreasuryData(address, address, uint256).selector
} {
    f@withrevert(e, args);
    satisfy !lastReverted;
}
