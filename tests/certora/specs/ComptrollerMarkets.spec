import "ComptrollerSetup.spec";
import "ComptrollerFlashNondet.spec";

/*
 * Step 7: market membership and pools (MarketFacet, FacetBase).
 * SP-5 is not in the Certora list (plan section 7), so `enterPool` is checked here only for INV-13.
 * Loops run at most twice (`loop_iter` 2, optimistic), so `enterMarkets`, `exitMarket` and `hasValidPoolBorrows`
 * are checked for accounts with at most two entered markets and for at most two markets per call.
 * ComptrollerMarkets_exit.conf reruns INV-8 and the `exitMarket` rules with `loop_iter` 3, so the swap and pop in
 * `exitMarket` is also checked when the market sits at index 2.
 */

/* ---------- INV-8 ---------- */

/// Ghost copy of `accountAssets` (length and entries), plus the last index each market was written at
ghost mapping(address => uint256) assetsLenG {
    init_state axiom forall address a. assetsLenG[a] == 0;
}
ghost mapping(address => mapping(uint256 => address)) assetsAtG;
ghost mapping(address => mapping(address => uint256)) assetPosG;

hook Sload uint256 v accountAssets[KEY address a].length {
    require assetsLenG[a] == v;
}
hook Sstore accountAssets[KEY address a].length uint256 v {
    assetsLenG[a] = v;
}
hook Sload address v accountAssets[KEY address a][INDEX uint256 i] {
    require assetsAtG[a][i] == v;
}
hook Sstore accountAssets[KEY address a][INDEX uint256 i] address v {
    assetsAtG[a][i] = v;
    // `pop` writes zero to the freed slot; that is not a market, so its position is not recorded
    if (v != 0) {
        assetPosG[a][v] = i;
    }
}

/// INV-8: market `m`'s Core pool membership flag for `a` is true exactly when `m` is in `accountAssets[a]`, and the
/// array has no duplicates. The second clause (every entry sits at its recorded position) gives the "no duplicates"
/// part: two equal entries would need two positions.
invariant membershipMatchesAssets(address a, address m)
    (membership(m, a) <=> (assetPosG[a][m] < assetsLenG[a] && assetsAtG[a][assetPosG[a][m]] == m)) &&
    (forall uint256 i. i < assetsLenG[a] => assetPosG[a][assetsAtG[a][i]] == i && assetsAtG[a][i] != 0)
    filtered { f -> notFallback(f) }
    {
        // The market the call adds or removes must satisfy INV-8 too, or a duplicate push looks possible
        // Safe (the `!= 0` requires below): an entered market must be listed, and `address(0)` is never listed, because
        // `__supportMarket` first calls `vToken.isVToken()`, which reverts at an address with no code (read, not proved)
        preserved enterMarketBehalf(address onBehalf, address vToken) with (env e) {
            require vToken != 0;
            requireInvariant membershipMatchesAssets(onBehalf, vToken);
        }
        preserved enterMarketForAccount(address account, address vToken) with (env e) {
            require vToken != 0;
            requireInvariant membershipMatchesAssets(account, vToken);
        }
        preserved enterMarkets(address[] vTokens) with (env e) {
            require vTokens[0] != 0 && vTokens[1] != 0;
            requireInvariant membershipMatchesAssets(e.msg.sender, vTokens[0]);
            requireInvariant membershipMatchesAssets(e.msg.sender, vTokens[1]);
            // ComptrollerMarkets_exit.conf unrolls the loop 3 times, so the third entry needs the same assumptions
            require vTokens[2] != 0;
            requireInvariant membershipMatchesAssets(e.msg.sender, vTokens[2]);
        }
        preserved exitMarket(address vToken) with (env e) {
            requireInvariant membershipMatchesAssets(e.msg.sender, vToken);
        }
        preserved borrowAllowed(address vToken, address borrower, uint256 amount) with (env e) {
            require vToken != 0;
            requireInvariant membershipMatchesAssets(borrower, vToken);
        }
    }

/// INV-8, second part: pool market entries never set `accountMembership`
invariant poolEntriesNeverSetMembership(uint96 poolId, address m, address a)
    poolId != 0 => !poolMembership(poolId, m, a)
    filtered { f -> notFallback(f) }

/// Vacuity for INV-8: entering and exiting both change membership
rule enterMarketSatisfy(env e, address onBehalf, address vToken) {
    bool before = membership(vToken, onBehalf);
    enterMarketBehalf(e, onBehalf, vToken);
    satisfy !before && membership(vToken, onBehalf);
}

rule exitMarketSatisfy(env e, address vToken) {
    bool before = membership(vToken, e.msg.sender);
    exitMarket(e, vToken);
    satisfy before && !membership(vToken, e.msg.sender);
}

/* ---------- SP-1 for exitMarket ---------- */

/// SP-1 (exitMarket): leaving a market succeeds only with no borrow there, and only if redeeming the whole balance
/// leaves no shortfall under the collateral factor weighting (as the Lens computes it)
rule exitMarketKeepsNoShortfall(env e, address vToken) {
    bool wasMember = membership(vToken, e.msg.sender);
    uint256 tokensHeld = snapTokensG(vToken, e.msg.sender);
    uint256 owed = snapBorrowG(vToken, e.msg.sender);
    exitMarket(e, vToken);
    bool left = wasMember && !membership(vToken, e.msg.sender);
    assert left => owed == 0;
    assert left => lensErrG(e.msg.sender, vToken, tokensHeld, 0, 0) == 0 &&
                   lensShortfallG(e.msg.sender, vToken, tokensHeld, 0, 0) == 0;
}

/// SP-1 (exitMarket): refused while the user borrows from that market
rule exitMarketRefusedWithBorrow(env e, address vToken) {
    bool wasMember = membership(vToken, e.msg.sender);
    require snapBorrowG(vToken, e.msg.sender) != 0;
    exitMarket(e, vToken);
    assert membership(vToken, e.msg.sender) == wasMember;
}

/* ---------- INV-13 ---------- */

/// INV-13, first part: a user's pool id always names an existing pool
invariant userPoolExists(address a)
    userPoolId(a) <= lastPoolId()
    filtered { f -> notFallback(f) }

/// INV-13, second part, at its two entry points: entering a pool needs every borrowed market to be borrowable there
/// (and no VAI debt outside the Core pool); borrowing needs the market to be borrowable in the user's active pool.
/// Governance calls (`setIsBorrowAllowed`, `removePoolMarket`, `setPoolActive`) can break it and are not checked.
rule enterPoolKeepsBorrowsAllowed(env e, uint96 poolId, uint256 i) {
    require i < assetsLength(e.msg.sender);
    address asset = assetAt(e.msg.sender, i);
    uint256 vai = mintedVAIs(e.msg.sender);
    enterPool(e, poolId);
    assert userPoolId(e.msg.sender) == poolId;
    assert poolId == 0 || poolActive(poolId);
    assert borrowBalanceG(asset, e.msg.sender) > 0 => marketBorrowAllowed(poolId, asset);
    assert poolId != 0 => vai == 0;
    assert lensErrG(e.msg.sender, 0, 0, 0, 0) == 0 && lensShortfallG(e.msg.sender, 0, 0, 0, 0) == 0;
}

rule enterPoolSatisfy(env e, uint96 poolId) {
    enterPool(e, poolId);
    satisfy poolId != 0;
}

rule borrowAllowedRespectsPool(env e, address vToken, address borrower, uint256 amount) {
    uint96 pool = userPoolId(borrower);
    uint256 err = borrowAllowed(e, vToken, borrower, amount);
    assert marketBorrowAllowed(pool, vToken);
    assert pool == 0 || poolActive(pool);
}

rule borrowAllowedSatisfy(env e, address vToken, address borrower, uint256 amount) {
    uint256 err = borrowAllowed(e, vToken, borrower, amount);
    satisfy err == 0 && userPoolId(borrower) != 0;
}

/* ---------- SP-34 ---------- */

/// SP-34 (enterMarketBehalf): entering for another account needs that account's approval
rule enterMarketBehalfNeedsApproval(env e, address onBehalf, address vToken) {
    bool approved = approvedDelegates(onBehalf, e.msg.sender);
    enterMarketBehalf(e, onBehalf, vToken);
    assert e.msg.sender == onBehalf || approved;
}

/// SP-34 (updateDelegate): an approval changes only through `updateDelegate`, by the approver
rule approvalChangesOnlyByApprover(env e, method f, calldataarg args, address approver, address delegate)
    filtered { f -> notFallback(f) && !f.isView }
{
    bool before = approvedDelegates(approver, delegate);
    f(e, args);
    assert approvedDelegates(approver, delegate) != before =>
        f.selector == sig:updateDelegate(address, bool).selector && e.msg.sender == approver;
}

rule approvalChangesSatisfy(env e, address delegate, bool approved) {
    updateDelegate(e, delegate, approved);
    satisfy approvedDelegates(e.msg.sender, delegate) == approved;
}

/* ---------- item 5: getLiquidationParams ---------- */

/// Core pool or inactive pool: Core values. Active pool: the pool market's values, or Core values when the pool
/// market is not listed and fallback is on; zeros when it is not listed and fallback is off.
/// A pool market (pool id not 0) that is not listed holds no risk values: every setter calls `ensureListed`, and
/// `removePoolMarket` deletes the whole entry
invariant unlistedPoolMarketIsEmpty(uint96 poolId, address vToken)
    poolId != 0 && !marketListed(poolId, vToken) =>
        marketCF(poolId, vToken) == 0 && marketLT(poolId, vToken) == 0 && marketLI(poolId, vToken) == 0
    filtered { f -> notFallback(f) }

/// Vacuity for the invariant above: removing a listed pool market is reachable
rule unlistedPoolMarketSatisfy(env e, uint96 poolId, address vToken) {
    require marketListed(poolId, vToken);
    removePoolMarket(e, poolId, vToken);
    satisfy !marketListed(poolId, vToken);
}

rule liquidationParamsSource(uint96 poolId, address vToken) {
    requireInvariant unlistedPoolMarketIsEmpty(poolId, vToken);
    uint256 cf; uint256 lt; uint256 li;
    cf, lt, li = liquidationParams(poolId, vToken);
    bool useCore = poolId == 0 || !poolActive(poolId) || (!marketListed(poolId, vToken) && poolFallback(poolId));
    uint96 source = useCore ? 0 : poolId;
    assert cf == marketCF(source, vToken) && lt == marketLT(source, vToken) && li == marketLI(source, vToken);
    assert !useCore && !marketListed(poolId, vToken) => cf == 0 && lt == 0 && li == 0;
}

rule liquidationParamsSatisfy(uint96 poolId, address vToken) {
    uint256 cf; uint256 lt; uint256 li;
    cf, lt, li = liquidationParams(poolId, vToken);
    satisfy poolId != 0 && poolActive(poolId) && marketListed(poolId, vToken) && cf > 0;
}

/* ---------- item 6: the three checks revert in exactly their case ---------- */

rule protocolPauseCheckExact() {
    checkProtocolPause@withrevert();
    assert lastReverted <=> protocolPaused();
}

rule actionPauseCheckExact(address market, uint8 action) {
    // Safe: `Action` has 9 values; the wrapper converting a larger value panics before the check runs
    require action <= 8;
    bool paused = actionPausedFlag(market, action);
    checkActionPause@withrevert(market, action);
    assert lastReverted <=> paused;
}

rule ensureListedCheckExact(uint96 poolId, address vToken) {
    ensureListedMarket@withrevert(poolId, vToken);
    assert lastReverted <=> !marketListed(poolId, vToken);
}
