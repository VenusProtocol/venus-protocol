/*
 * VAIController `getMintableVAI`: the limit `mintVAI` enforces (SP-27). VAIController.spec summarizes it as any
 * value; this spec checks the real code.
 *
 * Summaries:
 * - `comptroller` is `LensComptrollerModel` (market list, collateral factor); `mintedVAIs`, `vaiMintRate` and
 *   `deviationBoundedOracle` are ghosts.
 * - Each market's `getAccountSnapshot` and the bounded oracle answer from ghosts; `isUserPrimeHolder` is a ghost.
 * - At most 2 markets per account (loop bound).
 */

using LensComptrollerModel as cm;

methods {
    function cm.assetsLength(address) external returns (uint256) envfree;
    function cm.assetAt(address, uint256) external returns (address) envfree;
    function cm.collateralFactor(address) external returns (uint256) envfree;
    function comptroller() external returns (address) envfree;
    function prime() external returns (address) envfree;
    function mintEnabledOnlyForPrimeHolder() external returns (bool) envfree;

    function _.deviationBoundedOracle() external => boundedOracleG expect address;
    function _.mintedVAIs(address a) external => mintedG[a] expect uint256;
    function _.vaiMintRate() external => mintRateG expect uint256;
    function _.isUserPrimeHolder(address a) external => primeHolderG[a] expect bool;
    function _.getAccountSnapshot(address a) external => snapshotCVL(calledContract, a) expect (uint256, uint256, uint256, uint256);
    function _.getBoundedPricesView(address m) external => boundedCVL(m) expect (uint256, uint256);
}

definition MANTISSA() returns mathint = 10^18;
definition REJECTION() returns uint256 = 2;

persistent ghost address boundedOracleG;
persistent ghost mapping(address => uint256) mintedG;
persistent ghost uint256 mintRateG;
persistent ghost mapping(address => bool) primeHolderG;
persistent ghost mapping(address => mapping(address => uint256)) snapErrG;
persistent ghost mapping(address => mapping(address => uint256)) balG;
persistent ghost mapping(address => mapping(address => uint256)) borrowG;
persistent ghost mapping(address => mapping(address => uint256)) snapRateG;
persistent ghost mapping(address => uint256) boundedCollG;
persistent ghost mapping(address => uint256) boundedDebtG;

function snapshotCVL(address m, address a) returns (uint256, uint256, uint256, uint256) {
    return (snapErrG[m][a], balG[m][a], borrowG[m][a], snapRateG[m][a]);
}

function boundedCVL(address m) returns (uint256, uint256) {
    return (boundedCollG[m], boundedDebtG[m]);
}

/// One market's supply value (rate x bounded collateral price rounded half up, then x balance and x collateral
/// factor, each rounded down) and debt value at the bounded debt price (`VAIController.sol:485-532`)
function termsOf(address a, address m) returns (mathint, mathint) {
    mathint t = (snapRateG[m][a] * boundedCollG[m] + MANTISSA() / 2) / MANTISSA();
    mathint supply = (t * balG[m][a] / MANTISSA()) * cm.collateralFactor(m) / MANTISSA();
    mathint debt = boundedDebtG[m] * borrowG[m][a] / MANTISSA();
    return (supply, debt);
}

/// Mintable VAI = total supply value x vaiMintRate / 10000 - (total debt value + VAI debt), summed over every market
/// in the minter's list; when that is negative the call is rejected
rule mintableMatchesFormula(env e, address minter) {
    require e.msg.value == 0;
    require comptroller() == cm;
    uint256 len = cm.assetsLength(minter);
    require len <= 2; // loop bound
    mathint s0 = 0; mathint d0 = 0; mathint s1 = 0; mathint d1 = 0;
    if (len > 0) {
        s0, d0 = termsOf(minter, cm.assetAt(minter, 0));
    }
    if (len > 1) {
        s1, d1 = termsOf(minter, cm.assetAt(minter, 1));
    }
    mathint vaiDebt = mintedG[minter] > 0 ? to_mathint(getVAIRepayAmount(e, minter)) : 0;
    mathint mintable = (s0 + s1) * mintRateG / 10000 - (d0 + d1 + vaiDebt);

    uint256 err; uint256 amount;
    err, amount = getMintableVAI(e, minter);

    assert err == 0 => mintable >= 0 && to_mathint(amount) == mintable;
    assert err == 0 => !mintEnabledOnlyForPrimeHolder() || prime() == 0 || primeHolderG[minter];
}

rule mintableMatchesFormulaSatisfy(env e, address minter) {
    require comptroller() == cm;
    require cm.assetsLength(minter) == 2;
    uint256 err; uint256 amount;
    err, amount = getMintableVAI(e, minter);
    satisfy err == 0 && amount > 0 && borrowG[cm.assetAt(minter, 1)][minter] > 0;
}

/// A minter whose debt is above its mintable limit gets REJECTION, never a positive amount
rule overLimitIsRejected(env e, address minter) {
    require e.msg.value == 0;
    require comptroller() == cm;
    uint256 len = cm.assetsLength(minter);
    require len <= 2; // loop bound
    mathint s0 = 0; mathint d0 = 0; mathint s1 = 0; mathint d1 = 0;
    if (len > 0) {
        s0, d0 = termsOf(minter, cm.assetAt(minter, 0));
    }
    if (len > 1) {
        s1, d1 = termsOf(minter, cm.assetAt(minter, 1));
    }
    mathint vaiDebt = mintedG[minter] > 0 ? to_mathint(getVAIRepayAmount(e, minter)) : 0;
    require (s0 + s1) * mintRateG / 10000 < d0 + d1 + vaiDebt;

    uint256 err; uint256 amount;
    err, amount = getMintableVAI(e, minter);

    assert err != 0 && amount == 0;
}
