import "ComptrollerSetup.spec";
import "ComptrollerFlashNondet.spec";

/*
 * Step 6: risk parameter setters (SetterFacet). INV-9, INV-10 and INV-11 are proved across every function of the
 * ComptrollerPolicy facet build (exit check), not only the setters, so item 6 (pool setters cannot break INV-9 or INV-10) is covered
 * by the same invariants.
 *
 * INV-9 and INV-10 are stated for every (pool, market) slot, listed or not. That is stronger than the plan's
 * "every listed market" and is what makes them inductive: `unlistMarket` keeps the old threshold and incentive,
 * and listing again must start from values that already satisfy the bounds.
 */

/// INV-9: collateralFactor <= liquidationThreshold <= 1e18, for every pool id and market
invariant collateralFactorBounded(uint96 poolId, address vToken)
    marketCF(poolId, vToken) <= marketLT(poolId, vToken) && marketLT(poolId, vToken) <= 10^18
    filtered { f -> notFallback(f) }

/// INV-10: an incentive, once set, is at least 1e18, and threshold x incentive < 1e36
invariant liquidationParamsSafe(uint96 poolId, address vToken)
    (marketLI(poolId, vToken) == 0 || marketLI(poolId, vToken) >= 10^18) &&
    marketLT(poolId, vToken) * marketLI(poolId, vToken) < 10^36
    filtered { f -> notFallback(f) }

/// INV-11: once set, the close factor lies in [0.05e18, 0.9e18]; before the first set it is 0
invariant closeFactorBounded()
    closeFactorMantissa() == 0 ||
    (closeFactorMantissa() >= 5 * 10^16 && closeFactorMantissa() <= 9 * 10^17)
    filtered { f -> notFallback(f) }

/// Vacuity for INV-9 and INV-10: both setters can store a nonzero value
rule collateralFactorSetSatisfy(env e, uint96 poolId, address vToken, uint256 cf, uint256 lt) {
    setCollateralFactor(e, poolId, vToken, cf, lt);
    satisfy marketCF(poolId, vToken) == cf && cf > 0;
}

rule liquidationIncentiveSetSatisfy(env e, uint96 poolId, address vToken, uint256 li) {
    setLiquidationIncentive(e, poolId, vToken, li);
    satisfy marketLI(poolId, vToken) == li && li > 0;
}

rule closeFactorSetSatisfy(env e, uint256 cf) {
    setCloseFactor(e, cf);
    satisfy closeFactorMantissa() == cf && cf > 0;
}

/* ---------- items 4 and 5: caps, pause and forced liquidation flags ---------- */

definition isCapSetter(method f) returns bool =
    f.selector == sig:setMarketBorrowCaps(address[], uint256[]).selector ||
    f.selector == sig:_setMarketBorrowCaps(address[], uint256[]).selector ||
    f.selector == sig:setMarketSupplyCaps(address[], uint256[]).selector ||
    f.selector == sig:_setMarketSupplyCaps(address[], uint256[]).selector;

definition isBorrowCapSetter(method f) returns bool =
    f.selector == sig:setMarketBorrowCaps(address[], uint256[]).selector ||
    f.selector == sig:_setMarketBorrowCaps(address[], uint256[]).selector;

definition isSupplyCapSetter(method f) returns bool =
    f.selector == sig:setMarketSupplyCaps(address[], uint256[]).selector ||
    f.selector == sig:_setMarketSupplyCaps(address[], uint256[]).selector;

definition isActionPauseSetter(method f) returns bool =
    f.selector == sig:setActionsPaused(address[], ComptrollerHarness.Action[], bool).selector ||
    f.selector == sig:_setActionsPaused(address[], ComptrollerHarness.Action[], bool).selector;

definition isForcedLiquidationSetter(method f) returns bool =
    f.selector == sig:setForcedLiquidation(address, bool).selector ||
    f.selector == sig:_setForcedLiquidation(address, bool).selector;

/// Item 4: caps change only through their own setters, called by a caller the Access Control Manager allows
rule capsChangeOnlyByAllowedSetter(env e, method f, calldataarg args, address vToken) filtered { f -> notFallback(f) && !f.isView } {
    uint256 borrowCap0 = borrowCaps(vToken);
    uint256 supplyCap0 = supplyCaps(vToken);
    f(e, args);
    assert borrowCaps(vToken) != borrowCap0 => isBorrowCapSetter(f) && aclAllowedG(e.msg.sender);
    assert supplyCaps(vToken) != supplyCap0 => isSupplyCapSetter(f) && aclAllowedG(e.msg.sender);
}

rule capsChangeSatisfy(env e, method f, calldataarg args, address vToken) filtered { f -> isCapSetter(f) } {
    uint256 borrowCap0 = borrowCaps(vToken);
    uint256 supplyCap0 = supplyCaps(vToken);
    f(e, args);
    satisfy borrowCaps(vToken) != borrowCap0 || supplyCaps(vToken) != supplyCap0;
}

/// Item 5: each pause or forced liquidation flag changes only through its own setter, called by a caller the
/// Access Control Manager allows (so a setter for one flag never changes another)
rule flagsChangeOnlyByOwnSetter(env e, method f, calldataarg args, address market, uint256 action, address user)
    filtered { f -> notFallback(f) && !f.isView }
{
    bool action0 = actionPausedFlag(market, action);
    bool protocol0 = protocolPaused();
    bool flash0 = flashLoanPaused();
    bool forced0 = isForcedLiquidationEnabled(market);
    bool forcedUser0 = isForcedLiquidationEnabledForUser(user, market);
    f(e, args);
    bool allowed = aclAllowedG(e.msg.sender);
    assert actionPausedFlag(market, action) != action0 => isActionPauseSetter(f) && allowed;
    assert protocolPaused() != protocol0 => f.selector == sig:_setProtocolPaused(bool).selector && allowed;
    assert flashLoanPaused() != flash0 => f.selector == sig:setFlashLoanPaused(bool).selector && allowed;
    assert isForcedLiquidationEnabled(market) != forced0 => isForcedLiquidationSetter(f) && allowed;
    assert isForcedLiquidationEnabledForUser(user, market) != forcedUser0 =>
        f.selector == sig:_setForcedLiquidationForUser(address, address, bool).selector && allowed;
}

rule flagsChangeSatisfy(env e, bool state) {
    bool protocol0 = protocolPaused();
    _setProtocolPaused(e, state);
    satisfy protocolPaused() != protocol0;
}

/* ---------- item 7: SP-20 for every other setter ---------- */

definition isAdminSetter(method f) returns bool =
    f.selector == sig:_setAccessControl(address).selector ||
    f.selector == sig:setCloseFactor(uint256).selector ||
    f.selector == sig:_setCloseFactor(uint256).selector ||
    f.selector == sig:_setLiquidatorContract(address).selector ||
    f.selector == sig:_setPauseGuardian(address).selector ||
    f.selector == sig:setPriceOracle(address).selector ||
    f.selector == sig:_setPriceOracle(address).selector ||
    f.selector == sig:_setVAIController(address).selector ||
    f.selector == sig:_setVAIMintRate(uint256).selector ||
    f.selector == sig:_setComptrollerLens(address).selector ||
    f.selector == sig:_setVenusVAIVaultRate(uint256).selector ||
    f.selector == sig:_setVAIVaultInfo(address, uint256, uint256).selector ||
    f.selector == sig:setPrimeToken(address).selector ||
    f.selector == sig:_setPrimeToken(address).selector ||
    f.selector == sig:_setXVSToken(address).selector ||
    f.selector == sig:_setXVSVToken(address).selector;

definition isAclSetter(method f) returns bool =
    isCapSetter(f) || isActionPauseSetter(f) || isForcedLiquidationSetter(f) ||
    f.selector == sig:setCollateralFactor(address, uint256, uint256).selector ||
    f.selector == sig:setCollateralFactor(uint96, address, uint256, uint256).selector ||
    f.selector == sig:setLiquidationIncentive(address, uint256).selector ||
    f.selector == sig:setLiquidationIncentive(uint96, address, uint256).selector ||
    f.selector == sig:_setProtocolPaused(bool).selector ||
    f.selector == sig:_setForcedLiquidationForUser(address, address, bool).selector ||
    f.selector == sig:setWhiteListFlashLoanAccount(address, bool).selector ||
    f.selector == sig:setFlashLoanPaused(bool).selector ||
    f.selector == sig:setPoolLabel(uint96, string).selector ||
    f.selector == sig:setPoolActive(uint96, bool).selector ||
    f.selector == sig:setAllowCorePoolFallback(uint96, bool).selector ||
    f.selector == sig:setIsBorrowAllowed(uint96, address, bool).selector ||
    f.selector == sig:setDeviationBoundedOracle(address).selector;

/// SP-20 (SetterFacet): a setter called by a caller without its role changes no Comptroller storage. Roles: admin
/// (`ensureAdmin`), the Access Control Manager (`ensureAllowed`), admin or treasury guardian (`_setTreasuryData`),
/// the VAI controller (`setMintedVAIOf`).
rule settersRejectUnauthorizedCaller(env e, method f, calldataarg args) filtered {
    f -> isAdminSetter(f) || isAclSetter(f) ||
        f.selector == sig:_setTreasuryData(address, address, uint256).selector ||
        f.selector == sig:setMintedVAIOf(address, uint256).selector
} {
    bool authorized =
        (isAdminSetter(f) && e.msg.sender == admin()) ||
        (isAclSetter(f) && aclAllowedG(e.msg.sender)) ||
        (f.selector == sig:_setTreasuryData(address, address, uint256).selector &&
            (e.msg.sender == admin() || e.msg.sender == treasuryGuardian())) ||
        (f.selector == sig:setMintedVAIOf(address, uint256).selector && e.msg.sender == vaiController());
    storage before = lastStorage;
    f@withrevert(e, args);
    bool reverted = lastReverted;
    assert !authorized => reverted || lastStorage[currentContract] == before[currentContract];
}

/// Vacuity: every setter succeeds for an authorized caller in some state
rule settersSatisfy(env e, method f, calldataarg args) filtered {
    f -> isAdminSetter(f) || isAclSetter(f) ||
        f.selector == sig:_setTreasuryData(address, address, uint256).selector ||
        f.selector == sig:setMintedVAIOf(address, uint256).selector
} {
    f@withrevert(e, args);
    satisfy !lastReverted;
}

/// MarketFacet functions gated by the Access Control Manager: listing, unlisting, pools and entering a market for an
/// account. Each one starts with `ensureAllowed`, so a caller the manager does not allow always reverts.
definition isMarketAclFn(method f) returns bool =
    f.selector == sig:supportMarket(address).selector ||
    f.selector == sig:_supportMarket(address).selector ||
    f.selector == sig:unlistMarket(address).selector ||
    f.selector == sig:createPool(string).selector ||
    f.selector == sig:addPoolMarkets(uint96[], address[]).selector ||
    f.selector == sig:removePoolMarket(uint96, address).selector ||
    f.selector == sig:enterMarketForAccount(address, address).selector;

rule marketAdminRejectsUnauthorizedCaller(env e, method f, calldataarg args) filtered { f -> isMarketAclFn(f) } {
    bool allowed = aclAllowedG(e.msg.sender);
    f@withrevert(e, args);
    assert !allowed => lastReverted;
}

rule marketAdminSatisfy(env e, method f, calldataarg args) filtered { f -> isMarketAclFn(f) } {
    f@withrevert(e, args);
    satisfy !lastReverted;
}

/* ---------- Step 13 item 5: INV-17 ---------- */

/// INV-17: `mintedVAIs` changes only through `setMintedVAIOf`, called by the VAI controller while neither the
/// protocol nor VAI mint or repay is paused
rule mintedVAIsChangeOnlyByController(env e, method f, calldataarg args, address a) filtered { f -> notFallback(f) && !f.isView } {
    uint256 minted0 = mintedVAIs(a);
    address controller = vaiController();
    bool paused = protocolPaused() || mintVAIGuardianPaused() || repayVAIGuardianPaused();
    f(e, args);
    assert mintedVAIs(a) != minted0 =>
        f.selector == sig:setMintedVAIOf(address, uint256).selector && e.msg.sender == controller && !paused;
}

rule mintedVAIsSatisfy(env e, address a, uint256 amount) {
    uint256 minted0 = mintedVAIs(a);
    setMintedVAIOf(e, a, amount);
    satisfy mintedVAIs(a) != minted0;
}
