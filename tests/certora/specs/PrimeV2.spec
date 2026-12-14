import "OracleSummaries.spec";

/*
 * Step 12, PrimeV2: INV-25, INV-26, INV-27, SP-41, SP-42 (the parts listed below), SP-43, SP-44.
 *
 * Summaries and why each is safe:
 * - `Scores._calculateScore`: any value per (xvs, capital, alpha). The score math is Halmos work (plan Step 12).
 * - VToken views, XVSVault `getUserInfo`, oracle price updates, Comptroller `markets`, token `decimals`: views or
 *   price caches; they cannot call back into Prime (plan INV-25 asks for exactly this model).
 * - `underlying()`: a fixed address per vToken (the real value is immutable).
 * - PrimeLiquidityProvider: `tokenAmountAccrued` reads a ghost; `accrueTokens` may raise it by any amount;
 *   `releaseFunds` pays the whole accrued amount to Prime and sets it to 0 (PrimeLiquidityProvider.sol `releaseFunds`).
 *   The provider's own bounds are proved in PrimeLiquidityProvider.spec.
 * - Leaderboard `getEffectiveStake`: any value per user.
 * - Reward token balances: a ghost per token and account; `transfer` moves exactly the amount.
 * `initialize` is left out of the invariants: it runs once through the proxy, before any market or holder exists.
 */

methods {
    function accessControlManager() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
    function owner() external returns (address) envfree;
    function Scores._calculateScore(uint256 xvs, uint256 capital, uint256 an, uint256 ad) internal returns (uint256) => scoreCVL(xvs, capital, an, ad);

    // Views return any value. Typed CVL summaries rather than NONDET, so the return data is well formed and decoding
    // it cannot revert; under `capIncome` the values are bounded (see `viewBound`).
    function _.borrowBalanceStored(address u) external => borrowBalCVL(calledContract, u) expect uint256;
    function _.exchangeRateStored() external => exRateCVL(calledContract) expect uint256;
    function _.underlying() external => underlyingG(calledContract) expect address;
    function _.decimals() external => decimalsCVL(calledContract) expect uint8;
    function _.getUserInfo(address, uint256, address u) external => userInfoCVL(u) expect (uint256, uint256, uint256);
    function _.updateAssetPrice(address) external => NONDET;
    function _.updatePrice(address) external => NONDET;
    function _.markets(address) external => NONDET;
    function _.getEffectiveStake(address user) external => effectiveStakeG(user) expect uint256;

    function _.accrueTokens(address token) external => plpAccrueCVL(token) expect void;
    function _.tokenAmountAccrued(address token) external => plpAccruedG[token] expect uint256;
    function _.releaseFunds(address token) external => plpReleaseCVL(token) expect void;

    function _.balanceOf(address a) external => tokenBalG[calledContract][a] expect uint256;
    function _.transfer(address to, uint256 amount) external => moveCVL(calledContract, to, amount) expect bool;
    function _.isAllowedToCall(address caller, string) external => aclAllowedG(caller) expect bool;

    function totalTokens() external returns (uint256) envfree;
    function tokenLimit() external returns (uint256) envfree;
    function isPrimeHolder(address) external returns (bool) envfree;
    function pendingScoreUpdates() external returns (uint256) envfree;
    function mintThreshold() external returns (uint256) envfree;
    function mintDeadline() external returns (uint256) envfree;
    function primeLeaderboard() external returns (address) envfree;
    function unreleasedPLPIncome(address) external returns (uint256) envfree;
    function undistributedReward(address) external returns (uint256) envfree;
    function marketExists(address) external returns (bool) envfree;
    function marketRewardIndex(address) external returns (uint256) envfree;
    function marketSumScore(address) external returns (uint256) envfree;
    function userLifetimeAccrued(address, address) external returns (uint256) envfree;
    function marketSupplyMultiplier(address) external returns (uint256) envfree;
    function marketBorrowMultiplier(address) external returns (uint256) envfree;
    function userScore(address, address) external returns (uint256) envfree;
    function userAccrued(address, address) external returns (uint256) envfree;
    function userRewardIndex(address, address) external returns (uint256) envfree;
    function underlyingOf(address) external returns (address) envfree;
}

persistent ghost scoreG(uint256, uint256, uint256, uint256) returns uint256;

/// Under `capIncome` a score is at most 2^200: it is xvs^a x capital^(1-a), at most the larger of the two, and both
/// are token amounts (capital scaled to 18 decimals) far below 2^200
function scoreCVL(uint256 xvs, uint256 capital, uint256 an, uint256 ad) returns uint256 {
    require capIncome => scoreG(xvs, capital, an, ad) <= 2^200;
    return scoreG(xvs, capital, an, ad);
}
persistent ghost underlyingG(address) returns address;
persistent ghost effectiveStakeG(address) returns uint256;
persistent ghost aclAllowedG(address) returns bool;

ghost mapping(address => uint256) plpAccruedG;
ghost mapping(address => mapping(address => uint256)) tokenBalG;

/// Set only in `hookDoesNotRevert`; elsewhere it is unconstrained, so other rules still cover uncapped income
ghost bool capIncome;

function plpAccrueCVL(address token) {
    uint256 before = plpAccruedG[token];
    havoc plpAccruedG assuming forall address t. t == token ? plpAccruedG@new[t] >= before : plpAccruedG@new[t] == plpAccruedG@old[t];
    // Safe under `capIncome`: accrued income is a token amount the provider holds, so it is below the token's supply;
    // 2^128 is far above any BEP20 supply, and income * 1e18 then fits in uint256
    require capIncome => plpAccruedG[token] <= max_uint128;
}

persistent ghost borrowBalG(address, address) returns uint256;
persistent ghost exRateG(address) returns uint256;
persistent ghost decimalsG(address) returns uint8;
persistent ghost userXvsG(address) returns uint256;
persistent ghost userPendingWG(address) returns uint256;

/// Bounds that hold on chain, applied only under `capIncome`: token amounts (balances, debts, staked XVS) below
/// 2^96 (79 billion tokens at 18 decimals), exchange rates below 2^96 (live rates are near 2^88), decimals at most
/// 24 (`addMarket` rejects more). Prices come from `OracleSummaries.spec` and are bounded in `hookDoesNotRevert`.
function borrowBalCVL(address v, address u) returns uint256 {
    require capIncome => borrowBalG(v, u) <= 2^96;
    return borrowBalG(v, u);
}
function exRateCVL(address v) returns uint256 {
    require capIncome => exRateG(v) <= 2^96;
    return exRateG(v);
}
function decimalsCVL(address t) returns uint8 {
    require capIncome => decimalsG(t) <= 24;
    return decimalsG(t);
}
function userInfoCVL(address u) returns (uint256, uint256, uint256) {
    require capIncome => userXvsG(u) <= 2^96;
    uint256 rewardDebt;
    return (userXvsG(u), rewardDebt, userPendingWG(u));
}

function plpReleaseCVL(address token) {
    plpAccrueCVL(token);
    tokenBalG[token][currentContract] = require_uint256(tokenBalG[token][currentContract] + plpAccruedG[token]);
    plpAccruedG[token] = 0;
}

function moveCVL(address token, address to, uint256 amount) returns bool {
    require tokenBalG[token][currentContract] >= amount;
    tokenBalG[token][currentContract] = assert_uint256(tokenBalG[token][currentContract] - amount);
    tokenBalG[token][to] = require_uint256(tokenBalG[token][to] + amount);
    return true;
}

definition notInit(method f) returns bool =
    f.selector != sig:initialize(uint128, uint128, address, address, address, address, uint256).selector;

/* ---------- ghost sums ---------- */

ghost mapping(address => mathint) sumScoreG {
    init_state axiom forall address m. sumScoreG[m] == 0;
}
hook Sstore interests[KEY address m][KEY address u].score uint256 v (uint256 prev) {
    // Safe: `scoreMG` mirrors this slot (set on every store, checked on every load), so the old value is it
    require scoreMG[m][u] == prev;
    sumScoreG[m] = sumScoreG[m] + v - prev;
    scoreMG[m][u] = v;
}
hook Sload uint256 v interests[KEY address m][KEY address u].score {
    require scoreMG[m][u] == v;
}

/// Storage mirrors for `primeMarketsConsistent`: user scores, market `exists`, holders, and `_allMarkets`
ghost mapping(address => mapping(address => uint256)) scoreMG {
    init_state axiom forall address m. forall address u. scoreMG[m][u] == 0;
}
ghost mapping(address => bool) existsG {
    init_state axiom forall address m. !existsG[m];
}
hook Sload bool v markets[KEY address m].exists {
    require existsG[m] == v;
}
hook Sstore markets[KEY address m].exists bool v {
    existsG[m] = v;
}
ghost mapping(address => bool) holderG {
    init_state axiom forall address u. !holderG[u];
}
hook Sload bool v isPrimeHolder[KEY address u] {
    require holderG[u] == v;
}
ghost uint256 amLenG {
    init_state axiom amLenG == 0;
}
ghost mapping(uint256 => address) amAtG;
// Witness: the last `_allMarkets` slot written with market m. Lets the invariant say "m is in the list" without an
// `exists` quantifier, which the Prover cannot ground under a `forall`.
ghost mapping(address => uint256) amIdxG;
hook Sload uint256 v currentContract._allMarkets.length {
    require amLenG == v;
}
hook Sstore currentContract._allMarkets.length uint256 v {
    amLenG = v;
}
hook Sload address v _allMarkets[INDEX uint256 i] {
    require amAtG[i] == v;
}
hook Sstore _allMarkets[INDEX uint256 i] address v {
    amAtG[i] = v;
    // `pop` clears the freed slot with address 0; that write is not a market moving
    if (v != 0) {
        amIdxG[v] = i;
    }
}

ghost mathint holderCountG {
    init_state axiom holderCountG == 0;
}
hook Sstore isPrimeHolder[KEY address u] bool v (bool prev) {
    holderCountG = holderCountG + (v ? 1 : 0) - (prev ? 1 : 0);
    holderG[u] = v;
}

/* ---------- INV-25 ---------- */

/// Helper for INV-25 and INV-26: only a holder has a score, and only in a listed market; every listed market is in
/// `_allMarkets` once, and every entry is listed. `_burn` and `_initializeMarkets` loop over `_allMarkets`, so these
/// clauses are what lets them clear or set every score of a user.
invariant primeMarketsConsistent()
    (forall address m. forall address u. scoreMG[m][u] != 0 => holderG[u] && existsG[m])
    && (forall uint256 i. i < amLenG => existsG[amAtG[i]])
    && (forall address m. existsG[m] => amIdxG[m] < amLenG && amAtG[amIdxG[m]] == m)
    && (forall uint256 i. forall uint256 j. (i < amLenG && j < amLenG && amAtG[i] == amAtG[j]) => i == j)
    && !existsG[0]
    filtered { f -> notInit(f) }
    {
        preserved addMarket(address market, uint256 supplyMultiplier, uint256 borrowMultiplier) with (env e) {
            // Safe: the real Comptroller never lists address 0 (`markets(0).isListed` is false), so `addMarket(0)`
            // reverts at `InvalidVToken`; the summary of `markets` answers freely
            require market != 0;
        }
        preserved removeMarket(address market) with (env e) {
            requireInvariant sumOfScoresMatches(market);
            // Safe: `sumScoreG` is the exact sum of the market's member scores (`sumOfScoresMatches`), all of
            // them non-negative, so no single score exceeds it. The Prover cannot derive this from the sum alone.
            require forall address u. to_mathint(scoreMG[market][u]) <= sumScoreG[market];
        }
    }

rule primeMarketsSatisfy(env e, address user) {
    requireInvariant primeMarketsConsistent();
    issue(e, user);
    satisfy amLenG > 0 && holderG[user];
}

/// INV-25: a market's `sumOfMembersScore` is the sum of its users' scores, and is 0 for an unlisted market
invariant sumOfScoresMatches(address m)
    to_mathint(marketSumScore(m)) == sumScoreG[m] && (!marketExists(m) => marketSumScore(m) == 0)
    filtered { f -> notInit(f) }
    {
        preserved with (env e) {
            requireInvariant primeMarketsConsistent();
        }
    }

rule scoreChangesSatisfy(env e, address user, address market) {
    uint256 s0 = marketSumScore(market);
    accrueInterestAndUpdateScore(e, user, market);
    satisfy marketSumScore(market) != s0;
}

/* ---------- INV-26 ---------- */

/// INV-26: while a market exists its reward index never decreases
rule rewardIndexNeverDecreases(env e, method f, calldataarg args, address m) filtered { f -> notInit(f) && !f.isView } {
    bool existed = marketExists(m);
    uint256 index0 = marketRewardIndex(m);
    f(e, args);
    assert existed && marketExists(m) => marketRewardIndex(m) >= index0;
}

rule rewardIndexSatisfy(env e, address m) {
    uint256 index0 = marketRewardIndex(m);
    accrueInterest(e, m);
    satisfy marketRewardIndex(m) > index0;
}

/// INV-26: a holder with a nonzero score has a recorded index at most the market's
invariant userIndexAtMostMarket(address m, address u)
    marketExists(m) && userScore(m, u) != 0 => userRewardIndex(m, u) <= marketRewardIndex(m)
    filtered { f -> notInit(f) }
    {
        preserved with (env e) {
            requireInvariant primeMarketsConsistent();
        }
    }

/// INV-26: `unreleasedPLPIncome` never exceeds what the provider reports as accrued
invariant unreleasedAtMostAccrued(address token)
    unreleasedPLPIncome(token) <= plpAccruedG[token]
    filtered { f -> notInit(f) }

/* ---------- INV-27 ---------- */

/// INV-27: `totalTokens` counts the holders and stays within `tokenLimit`
invariant holderCountMatches()
    to_mathint(totalTokens()) == holderCountG && totalTokens() <= tokenLimit()
    filtered { f -> notInit(f) }

rule holderCountSatisfy(env e, address user) {
    issue(e, user);
    satisfy totalTokens() > 0;
}

/* ---------- SP-41 ---------- */

/// SP-41: for a market Prime does not support or a user who is not a holder, the hook call changes nothing
rule hookNoEffectForNonMember(env e, address user, address market) {
    require !marketExists(market) || !isPrimeHolder(user);
    storage before = lastStorage;
    accrueInterestAndUpdateScore(e, user, market);
    assert lastStorage[currentContract] == before[currentContract];
}

/// SP-41: with views and the provider that do not revert, the hook call does not revert (so Prime cannot block a
/// Core action by another path)
rule hookDoesNotRevert(env e, address user, address market) {
    require e.msg.value == 0;
    require capIncome;
    requireInvariant primeMarketsConsistent();
    requireInvariant sumOfScoresMatches(market);
    requireInvariant unreleasedAtMostAccrued(underlyingOf(market));
    requireInvariant userIndexAtMostMarket(market, user);
    require userScore(market, user) <= marketSumScore(market);
    // Same bound as `capIncome`: the parked income is token amounts, below the token's supply and so below 2^128
    require undistributedReward(underlyingOf(market)) <= max_uint128;
    // Safe: each accrual adds income x 1e18 / sum of scores to the index, and every score change accrues first.
    // So the user's index gap times their score (at most the sum at each step) is at most total income x 1e18,
    // below 2^188, and the index itself grows by at most that per unit of score. 2^190 leaves room for one more
    // accrual inside this call.
    require to_mathint(marketRewardIndex(market) - userRewardIndex(market, user)) * userScore(market, user) <= 2^190;
    require marketRewardIndex(market) <= 2^190;
    // Safe: the user's vToken balance is a token amount (bound as above). Multipliers are set by the admin near
    // 1e18 (about 2^60); 2^62 keeps xvsPrice x xvs x multiplier below 2^256.
    require tokenBalG[market][user] <= 2^96;
    require marketSupplyMultiplier(market) <= 2^62 && marketBorrowMultiplier(market) <= 2^62;
    // Safe: the XVS price (`getPrice`, 18 decimals) is below 2^96, and an underlying price (USD x 1e36 /
    // 10^decimals) below 2^120, which is a $1.3e18 token at 18 decimals or $1.3e6 at 6. With the bounds above
    // the score math in `_calculateScore` cannot overflow.
    require forall address a. assetPriceG[a] <= 2^96;
    require forall address v. spotPriceG[v] <= 2^120;
    // Safe: a user's unclaimed reward is a token amount paid out of the provider's income, so below 2^128
    require userAccrued(market, user) <= max_uint128 && userLifetimeAccrued(market, user) <= max_uint128;
    // Safe: the sum of scores is a sum of member scores (each at most 2^200, see `scoreCVL`) over far fewer than
    // 2^50 members
    require marketSumScore(market) <= 2^250;
    accrueInterestAndUpdateScore@withrevert(e, user, market);
    assert !lastReverted;
}

/* ---------- SP-42 (parts checked here) ---------- */

/// SP-42: income that arrives while no member has a score goes to `undistributedReward` in full; income moved into
/// the index is at most the income that arrived, and only what the index actually pays out is marked used, so the
/// rounding remainder stays pending; income too small to move the index stays pending
rule incomeIsNeverLost(env e, address m) {
    address token = underlyingOf(m);
    requireInvariant unreleasedAtMostAccrued(token);
    uint256 scoreSum = marketSumScore(m);
    uint256 unreleased0 = unreleasedPLPIncome(token);
    uint256 undistributed0 = undistributedReward(token);
    uint256 index0 = marketRewardIndex(m);
    accrueInterest(e, m);
    mathint income = plpAccruedG[token] - unreleased0;
    assert scoreSum == 0 => to_mathint(undistributedReward(token)) == undistributed0 + income &&
                       unreleasedPLPIncome(token) == plpAccruedG[token];
    assert scoreSum != 0 => unreleasedPLPIncome(token) - unreleased0 <= income &&
                       undistributedReward(token) == undistributed0;
    assert scoreSum != 0 && marketRewardIndex(m) == index0 => unreleasedPLPIncome(token) == unreleased0;
    assert scoreSum != 0 => unreleasedPLPIncome(token) - unreleased0 ==
                       ((marketRewardIndex(m) - index0) * scoreSum) / 10^18;
}

/// SP-42: a claim pays at most what the user had accrued plus what the index owes them
rule claimPaysAtMostOwed(env e, address vToken, address user) {
    address token = underlyingOf(vToken);
    require user != currentContract;
    uint256 bal0 = tokenBalG[token][user];
    uint256 accrued0 = userAccrued(vToken, user);
    uint256 score = userScore(vToken, user);
    uint256 userIndex0 = userRewardIndex(vToken, user);
    claimInterest(e, vToken, user);
    mathint paid = tokenBalG[token][user] - bal0;
    mathint owed = isPrimeHolder(user) && marketExists(vToken)
        ? accrued0 + ((marketRewardIndex(vToken) - userIndex0) * score) / 10^18
        : to_mathint(accrued0);
    assert paid + userAccrued(vToken, user) <= owed;
}

/* ---------- SP-43 ---------- */

/// SP-43: apart from the market wide `accrueInterest`, the hook call writes only that user's entry and the sum
rule hookTouchesOnlyThatUser(env e, address user, address market, address other, address m2) {
    require other != user;
    uint256 a0 = userAccrued(m2, other);
    uint256 s0 = userScore(m2, other);
    uint256 i0 = userRewardIndex(m2, other);
    uint256 ua0 = userAccrued(m2, user);
    uint256 us0 = userScore(m2, user);
    accrueInterestAndUpdateScore(e, user, market);
    assert userAccrued(m2, other) == a0 && userScore(m2, other) == s0 && userRewardIndex(m2, other) == i0;
    assert m2 != market => userAccrued(m2, user) == ua0 && userScore(m2, user) == us0;
}

/* ---------- SP-44 ---------- */

/// SP-44: `claimPrime` succeeds only with a leaderboard score at least the threshold, an open window, and no
/// pending score update
rule claimPrimeOnlyWhenEligible(env e, address user) {
    uint256 threshold = mintThreshold();
    uint256 deadline = mintDeadline();
    uint256 pending = pendingScoreUpdates();
    claimPrime(e, user);
    assert threshold != 0 && effectiveStakeG(user) >= threshold;
    assert deadline == 0 || e.block.timestamp <= deadline;
    assert pending == 0;
    assert isPrimeHolder(user);
}

rule claimPrimeSatisfy(env e, address user) {
    claimPrime(e, user);
    satisfy totalTokens() > 0;
}

/// SP-44: `issue`, `burn` and their batches need the Access Control Manager
rule issueBurnNeedAcl(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:issue(address).selector || f.selector == sig:burn(address).selector ||
         f.selector == sig:issueBatch(address[]).selector || f.selector == sig:burnBatch(address[]).selector
} {
    f(e, args);
    assert aclAllowedG(e.msg.sender);
}

/// SP-44: `removeMarket` succeeds only for a market with no scored members
rule removeMarketOnlyWhenEmpty(env e, address m) {
    uint256 scoreSum = marketSumScore(m);
    removeMarket(e, m);
    assert scoreSum == 0;
}

/// SP-42 (removal): `removeMarket` first flushes the market's pending provider income into `undistributedReward`, so
/// none is stranded once the market is gone and can no longer accrue
rule removeMarketFlushesIncome(env e, address m) {
    address token = underlyingOf(m);
    requireInvariant unreleasedAtMostAccrued(token);
    uint256 unreleased0 = unreleasedPLPIncome(token);
    uint256 undistributed0 = undistributedReward(token);
    removeMarket(e, m);
    mathint income = plpAccruedG[token] - unreleased0;
    assert unreleasedPLPIncome(token) == plpAccruedG[token];
    assert to_mathint(undistributedReward(token)) == undistributed0 + income;
}

rule removeMarketSatisfy(env e, address m) {
    removeMarket(e, m);
    satisfy !marketExists(m);
}

/// SP-44: the one argument `accrueInterestAndUpdateScore` accepts only the leaderboard
rule singleArgHookOnlyLeaderboard(env e, address user) {
    address board = primeLeaderboard();
    accrueInterestAndUpdateScore(e, user);
    assert e.msg.sender == board;
}

/* ---------- item 6: SP-20 ---------- */

definition isPrimeAdmin(method f) returns bool =
    f.selector == sig:addMarket(address, uint256, uint256).selector ||
    f.selector == sig:removeMarket(address).selector ||
    f.selector == sig:setLimit(uint256).selector ||
    f.selector == sig:updateAlpha(uint128, uint128).selector ||
    f.selector == sig:updateMultipliers(address, uint256, uint256).selector ||
    f.selector == sig:pause().selector ||
    f.selector == sig:unpause().selector ||
    f.selector == sig:setMaxLoopsLimit(uint256).selector ||
    f.selector == sig:setPrimeLeaderboard(address).selector ||
    f.selector == sig:setMintThreshold(uint256, uint256).selector ||
    f.selector == sig:sweepUndistributed(address, address).selector ||
    f.selector == sig:recordCycleSnapshot(uint256).selector;

rule primeAdminRejectsUnauthorized(env e, method f, calldataarg args) filtered { f -> isPrimeAdmin(f) } {
    f(e, args);
    assert aclAllowedG(e.msg.sender);
}

rule primeAdminSatisfy(env e, method f, calldataarg args) filtered { f -> isPrimeAdmin(f) } {
    f@withrevert(e, args);
    satisfy !lastReverted;
}

definition isInitFn(method f) returns bool = !notInit(f);

/* ---------- owner and Access Control Manager address ---------- */

/// The owner, the pending owner and the Access Control Manager address change only through the owner, or through the
/// pending owner accepting. `initialize` is left out: it runs once on a fresh proxy.
rule primeOwnerRolesChangeOnlyByOwner(env e, method f, calldataarg args) filtered { f -> !f.isView && !isInitFn(f) } {
    address owner0 = owner();
    address pending0 = pendingOwner();
    address acm0 = accessControlManager();
    f(e, args);
    assert owner() != owner0 => e.msg.sender == owner0 || e.msg.sender == pending0;
    assert pendingOwner() != pending0 => e.msg.sender == owner0 || e.msg.sender == pending0;
    assert accessControlManager() != acm0 => e.msg.sender == owner0;
}

rule primeOwnerRolesChangeSatisfy(env e, address newOwner) {
    address pending0 = pendingOwner();
    transferOwnership(e, newOwner);
    satisfy pendingOwner() != pending0;
}
