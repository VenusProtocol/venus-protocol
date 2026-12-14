/*
 * ComptrollerLens: the account liquidity and seize math every policy hook relies on. SP-1, SP-3, SP-8, SP-29.
 * The Comptroller specs summarize the Lens as any value; these rules check the Lens itself.
 *
 * Summaries:
 * - `comptroller` is `LensComptrollerModel` (market list per account); every other Comptroller view is a ghost.
 * - Each market's `getAccountSnapshot`, `exchangeRateStored`, the spot oracle and the bounded oracle answer from
 *   ghosts, so the rules hold for any balances, rates and prices.
 * - At most 2 markets per account (loop bound).
 */

using LensComptrollerModel as cm;

methods {
    function cm.assetsLength(address) external returns (uint256) envfree;
    function cm.assetAt(address, uint256) external returns (address) envfree;

    function getHypotheticalAccountLiquidity(address, address, address, uint256, uint256, ComptrollerLens.WeightFunction) external returns (uint256, uint256, uint256) envfree;
    function liquidateCalculateSeizeTokens(address, address, address, uint256) external returns (uint256, uint256) envfree;
    function liquidateCalculateSeizeTokens(address, address, address, address, uint256) external returns (uint256, uint256) envfree;
    function liquidateVAICalculateSeizeTokens(address, address, uint256) external returns (uint256, uint256) envfree;

    function _.getAssetsIn(address) external => DISPATCHER(true);
    function _.oracle() external => spotOracleG expect address;
    function _.deviationBoundedOracle() external => boundedOracleG expect address;
    function _.vaiController() external => vaiControllerG expect address;
    function _.getEffectiveLtvFactor(address a, address m, uint8 w) external => ltvG[a][m][w] expect uint256;
    function _.getLiquidationIncentive(address m) external => incentiveG[m] expect uint256;
    function _.getEffectiveLiquidationIncentive(address a, address m) external => effIncentiveG[a][m] expect uint256;
    function _.getVAIRepayAmount(address a) external => vaiRepayG[a] expect uint256;

    function _.getAccountSnapshot(address a) external => snapshotCVL(calledContract, a) expect (uint256, uint256, uint256, uint256);
    function _.exchangeRateStored() external => rateG[calledContract] expect uint256;
    function _.getUnderlyingPrice(address m) external => spotG[m] expect uint256;
    function _.getBoundedPricesView(address m) external => boundedCVL(m) expect (uint256, uint256);
}

definition MANTISSA() returns mathint = 10^18;
definition PRICE_ERROR() returns uint256 = 13;
definition SNAPSHOT_ERROR() returns uint256 = 15;
definition CF() returns uint8 = 0;

/// The enum value as the uint8 the Comptroller receives
function weightIndex(ComptrollerLens.WeightFunction w) returns uint8 {
    return w == ComptrollerLens.WeightFunction.USE_COLLATERAL_FACTOR ? 0 : 1;
}

persistent ghost address spotOracleG;
persistent ghost address boundedOracleG;
persistent ghost address vaiControllerG;
persistent ghost mapping(address => mapping(address => mapping(uint8 => uint256))) ltvG;
persistent ghost mapping(address => uint256) incentiveG;
persistent ghost mapping(address => mapping(address => uint256)) effIncentiveG;
persistent ghost mapping(address => uint256) vaiRepayG;
persistent ghost mapping(address => mapping(address => uint256)) snapErrG;
persistent ghost mapping(address => mapping(address => uint256)) balG;
persistent ghost mapping(address => mapping(address => uint256)) borrowG;
persistent ghost mapping(address => mapping(address => uint256)) snapRateG;
persistent ghost mapping(address => uint256) rateG;
persistent ghost mapping(address => uint256) spotG;
persistent ghost mapping(address => uint256) boundedCollG;
persistent ghost mapping(address => uint256) boundedDebtG;

function snapshotCVL(address m, address a) returns (uint256, uint256, uint256, uint256) {
    return (snapErrG[m][a], balG[m][a], borrowG[m][a], snapRateG[m][a]);
}

function boundedCVL(address m) returns (uint256, uint256) {
    return (boundedCollG[m], boundedDebtG[m]);
}

/// A market the Lens skips: not the modified market, and no balance and no debt
function skipped(address a, address m, address modify) returns bool {
    return m != modify && balG[m][a] == 0 && borrowG[m][a] == 0;
}

/// The prices the Lens uses for `m`: bounded (collateral, debt) under the collateral factor, spot for both otherwise
function pricesOf(address m, uint8 w) returns (mathint, mathint) {
    if (w == CF()) {
        return (to_mathint(boundedCollG[m]), to_mathint(boundedDebtG[m]));
    }
    return (to_mathint(spotG[m]), to_mathint(spotG[m]));
}

/// One market's collateral and debt terms, each product rounded down as in `ComptrollerLens.sol:233-256`
function termsOf(address a, address m, uint8 w, address modify, uint256 redeemTokens, uint256 borrowAmount)
    returns (mathint, mathint) {
    if (skipped(a, m, modify)) {
        return (0, 0);
    }
    mathint cp; mathint dp;
    cp, dp = pricesOf(m, w);
    mathint t = ((ltvG[a][m][w] * snapRateG[m][a]) / MANTISSA()) * cp / MANTISSA();
    mathint coll = t * balG[m][a] / MANTISSA();
    mathint debt = dp * borrowG[m][a] / MANTISSA();
    mathint effects = m == modify ? t * redeemTokens / MANTISSA() + dp * borrowAmount / MANTISSA() : 0;
    return (coll, debt + effects);
}

/// A market the Lens prices has a nonzero price for the weighting used
function priced(address m, uint8 w) returns bool {
    return w == CF() ? (boundedCollG[m] != 0 && boundedDebtG[m] != 0) : spotG[m] != 0;
}

/* ---------- account liquidity (SP-1) ---------- */

/// Liquidity and shortfall are the weighted collateral minus the debt (plus the redeem and borrow effects on the
/// modified market, plus the VAI debt), summed over every market in the account's list
rule lensLiquidityMatchesFormula(address a, address modify, uint256 redeemTokens, uint256 borrowAmount, ComptrollerLens.WeightFunction w) {
    uint8 wi = weightIndex(w);
    uint256 len = cm.assetsLength(a);
    require len <= 2; // loop bound
    mathint c0 = 0; mathint d0 = 0; mathint c1 = 0; mathint d1 = 0;
    if (len > 0) {
        c0, d0 = termsOf(a, cm.assetAt(a, 0), wi, modify, redeemTokens, borrowAmount);
    }
    if (len > 1) {
        c1, d1 = termsOf(a, cm.assetAt(a, 1), wi, modify, redeemTokens, borrowAmount);
    }
    mathint vai = vaiControllerG != 0 ? to_mathint(vaiRepayG[a]) : 0;
    mathint coll = c0 + c1;
    mathint debt = d0 + d1 + vai;

    uint256 err; uint256 liquidity; uint256 shortfall;
    err, liquidity, shortfall = getHypotheticalAccountLiquidity(cm, a, modify, redeemTokens, borrowAmount, w);

    assert err == 0 && coll > debt => to_mathint(liquidity) == coll - debt && shortfall == 0;
    assert err == 0 && coll <= debt => liquidity == 0 && to_mathint(shortfall) == debt - coll;
}

rule lensLiquidityMatchesFormulaSatisfy(address a, address modify, uint256 redeemTokens, uint256 borrowAmount) {
    require cm.assetsLength(a) == 2;
    uint256 err; uint256 liquidity; uint256 shortfall;
    err, liquidity, shortfall = getHypotheticalAccountLiquidity(cm, a, modify, redeemTokens, borrowAmount, ComptrollerLens.WeightFunction.USE_COLLATERAL_FACTOR);
    satisfy err == 0 && shortfall > 0 && balG[cm.assetAt(a, 0)][a] > 0 && borrowG[cm.assetAt(a, 1)][a] > 0;
}

/// With every snapshot ok and every used market priced, the Lens answers without error
rule lensNoErrorWhenInputsValid(address a, address modify, uint256 redeemTokens, uint256 borrowAmount, ComptrollerLens.WeightFunction w) {
    uint8 wi = weightIndex(w);
    uint256 len = cm.assetsLength(a);
    require len <= 2; // loop bound
    if (len > 0) {
        address m0 = cm.assetAt(a, 0);
        require snapErrG[m0][a] == 0 && (skipped(a, m0, modify) || priced(m0, wi));
    }
    if (len > 1) {
        address m1 = cm.assetAt(a, 1);
        require snapErrG[m1][a] == 0 && (skipped(a, m1, modify) || priced(m1, wi));
    }
    uint256 err; uint256 liquidity; uint256 shortfall;
    err, liquidity, shortfall = getHypotheticalAccountLiquidity(cm, a, modify, redeemTokens, borrowAmount, w);
    assert err == 0;
}

/// SP-3: a zero price on a market the Lens uses gives PRICE_ERROR, and a failed snapshot gives SNAPSHOT_ERROR,
/// so no hook can pass on a missing price
rule lensZeroPriceIsPriceError(address a, address modify, uint256 redeemTokens, uint256 borrowAmount, ComptrollerLens.WeightFunction w) {
    uint8 wi = weightIndex(w);
    uint256 len = cm.assetsLength(a);
    require len >= 1 && len <= 2; // loop bound
    address m0 = cm.assetAt(a, 0);
    require snapErrG[m0][a] == 0;
    require !skipped(a, m0, modify) && !priced(m0, wi);
    uint256 err; uint256 liquidity; uint256 shortfall;
    err, liquidity, shortfall = getHypotheticalAccountLiquidity(cm, a, modify, redeemTokens, borrowAmount, w);
    assert err == PRICE_ERROR() && liquidity == 0 && shortfall == 0;
}

rule lensSnapshotErrorIsError(address a, address modify, uint256 redeemTokens, uint256 borrowAmount, ComptrollerLens.WeightFunction w) {
    uint8 wi = weightIndex(w);
    uint256 len = cm.assetsLength(a);
    require len >= 1 && len <= 2; // loop bound
    require snapErrG[cm.assetAt(a, 0)][a] != 0;
    uint256 err; uint256 liquidity; uint256 shortfall;
    err, liquidity, shortfall = getHypotheticalAccountLiquidity(cm, a, modify, redeemTokens, borrowAmount, w);
    assert err == SNAPSHOT_ERROR() && liquidity == 0 && shortfall == 0;
}

/* ---------- seize amount (SP-8, SP-29) ---------- */

/// seizeTokens = repay * incentive * borrowed price / (collateral price * collateral exchange rate), rounded down,
/// at spot prices; a zero spot price gives PRICE_ERROR
rule seizeTokensFormula(address borrowed, address collateral, uint256 repay) {
    mathint pb = spotG[borrowed];
    mathint pc = spotG[collateral];
    uint256 err; uint256 seize;
    err, seize = liquidateCalculateSeizeTokens(cm, borrowed, collateral, repay);
    assert (pb == 0 || pc == 0) <=> err == PRICE_ERROR();
    assert err == 0 => to_mathint(seize) == repay * incentiveG[collateral] * pb / (pc * rateG[collateral]);
}

/// Same, with the borrower's effective incentive (pool aware overload)
rule seizeTokensFormulaForBorrower(address borrower, address borrowed, address collateral, uint256 repay) {
    mathint pb = spotG[borrowed];
    mathint pc = spotG[collateral];
    uint256 err; uint256 seize;
    err, seize = liquidateCalculateSeizeTokens(borrower, cm, borrowed, collateral, repay);
    assert (pb == 0 || pc == 0) <=> err == PRICE_ERROR();
    assert err == 0 =>
        to_mathint(seize) == repay * effIncentiveG[borrower][collateral] * pb / (pc * rateG[collateral]);
}

/// VAI liquidation prices VAI at exactly 1e18 (SP-29)
rule seizeTokensFormulaVAI(address collateral, uint256 repay) {
    mathint pc = spotG[collateral];
    uint256 err; uint256 seize;
    err, seize = liquidateVAICalculateSeizeTokens(cm, collateral, repay);
    assert pc == 0 <=> err == PRICE_ERROR();
    assert err == 0 => to_mathint(seize) == repay * incentiveG[collateral] * MANTISSA() / (pc * rateG[collateral]);
}

rule seizeTokensFormulaSatisfy(address borrower, address borrowed, address collateral, uint256 repay) {
    uint256 err; uint256 seize;
    err, seize = liquidateCalculateSeizeTokens(borrower, cm, borrowed, collateral, repay);
    satisfy err == 0 && seize > 0;
}
