/*
 * Oracle summaries (plan section 1, "Oracles"). Any price, including zero, which the code must treat as an error.
 * Two oracles on two paths, summarized separately:
 * - Collateral factor path (borrow, redeem, transfer, enter pool): `deviationBoundedOracle.getBoundedPricesView`,
 *   a separate collateral price and debt price.
 * - Liquidation threshold path and seize math: spot `oracle.getUnderlyingPrice` (ResilientOracle).
 * A price is fixed per vToken within one rule. The non-view protection update is NONDET, so bounded prices do not
 * move across it inside one rule; a rule that reads liquidity on both sides of `borrowAllowed` must account for
 * that (Step 8/9). None of these summaries reverts; an oracle revert is an SP-19/SP-23 exception handled there.
 */

methods {
    function _.getUnderlyingPrice(address vToken) external => spotPriceG[vToken] expect uint256;
    function _.getBoundedPricesView(address vToken) external => boundedPricesCVL(vToken) expect (uint256, uint256);
    function _.getBoundedCollateralPriceView(address vToken) external => boundedCollateralPriceG[vToken] expect uint256;
    function _.getBoundedDebtPriceView(address vToken) external => boundedDebtPriceG[vToken] expect uint256;
    function _.getPrice(address asset) external => assetPriceG[asset] expect uint256;
    function _.updateProtectionState(address) external => NONDET;
}

persistent ghost mapping(address => uint256) spotPriceG;
/// Price by asset, for callers that ask by underlying (Prime, PegStability)
persistent ghost mapping(address => uint256) assetPriceG;
persistent ghost mapping(address => uint256) boundedCollateralPriceG;
persistent ghost mapping(address => uint256) boundedDebtPriceG;

function boundedPricesCVL(address vToken) returns (uint256, uint256) {
    return (boundedCollateralPriceG[vToken], boundedDebtPriceG[vToken]);
}
