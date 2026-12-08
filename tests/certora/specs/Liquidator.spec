/*
 * Step 16: Liquidator. SP-24, SP-25, SP-26 (BEP20 and VAI debt; vBNB debt is not covered), INV-20 and
 * the access part of SP-20.
 * Not written: item 3 (SP-6 to SP-12 end to end through the Liquidator). It needs the real VToken, Comptroller and
 * Liquidator in one scene; SP-6 to SP-12 are proved per contract in Steps 3 and 9 with any liquidator address.
 *
 * Summaries and why each is safe:
 * - Tokens and vTokens: balances are ghosts; `transfer` and `transferFrom` move exactly; `approve` and `allowance`
 *   are NONDET (they gate only reverts). Over-balance moves are not modelled (the real tokens revert).
 * - `vToken.liquidateBorrow` and `liquidateVAI`: take at most `repayAmount` of the debt token from the Liquidator and
 *   add a ghost amount of collateral vTokens to it; return a ghost error code. vBNB `liquidateBorrow` only adds
 *   collateral (the BNB sent is out of the token model).
 * - `redeem`: on a ghost success code, burns the vTokens and adds a ghost amount of underlying; on failure, no move.
 * - Comptroller and VAIController views answer from ghosts; `accrueVAIInterest`, `updateAssetsState` and WBNB
 *   `deposit` are NONDET.
 * - Loops run at most twice (`loop_iter` 2, optimistic), so `pendingRedeem` is covered up to length 2.
 */

methods {
    function wBNB() external returns (address) envfree;
    function _.balanceOf(address a) external => balG[calledContract][a] expect uint256;
    function _.transfer(address dst, uint256 amount) external => moveCVL(calledContract, currentContract, dst, amount) expect bool;
    function _.transferFrom(address src, address dst, uint256 amount) external => moveCVL(calledContract, src, dst, amount) expect bool;
    function _.approve(address, uint256) external => NONDET;
    function _.allowance(address, address) external => NONDET;
    function _.underlying() external => underlyingG(calledContract) expect address;
    function _.redeem(uint256 amount) external => redeemCVL(calledContract, amount) expect uint256;
    function _.liquidateBorrow(address borrower, uint256 amount, address coll) external => liqCVL(calledContract, amount, coll) expect uint256;
    function _.liquidateBorrow(address borrower, address coll) external => liqBnbCVL(coll) expect void;
    function _.liquidateVAI(address borrower, uint256 amount, address coll) external => liqVaiCVL(amount, coll) expect (uint256, uint256);

    function _.markets(address v) external => marketsCVL(v) expect (bool, uint256, bool);
    function _.getEffectiveLiquidationIncentive(address b, address v) external => incentiveG(b, v) expect uint256;
    function _.actionPaused(address, uint8) external => vaiLiqPausedG expect bool;
    function _.isForcedLiquidationEnabled(address v) external => forcedG(v) expect bool;
    function _.isForcedLiquidationEnabledForUser(address b, address v) external => forcedUserG(b, v) expect bool;
    function _.accrueVAIInterest() external => NONDET;
    function _.getVAIRepayAmount(address b) external => vaiDebtG(b) expect uint256;
    function _.getVAIAddress() external => vaiTokenG expect address;
    function _.updateAssetsState(address, address, uint8) external => NONDET;
    function _.deposit() external => NONDET;
    function _.isAllowedToCall(address caller, string) external => aclAllowedG(caller) expect bool;

    function vBnb() external returns (address) envfree;
    function vaiController() external returns (address) envfree;
    function treasuryPercentMantissa() external returns (uint256) envfree;
    function minLiquidatableVAI() external returns (uint256) envfree;
    function forceVAILiquidate() external returns (bool) envfree;
    function protocolShareReserve() external returns (address) envfree;
    function liquidationRestricted(address) external returns (bool) envfree;
    function allowedLiquidatorsByAccount(address, address) external returns (bool) envfree;
    function owner() external returns (address) envfree;
}

persistent ghost aclAllowedG(address) returns bool;
persistent ghost underlyingG(address) returns address;
persistent ghost listedG(address) returns bool;
persistent ghost incentiveG(address, address) returns uint256;
persistent ghost bool vaiLiqPausedG;
persistent ghost forcedG(address) returns bool;
persistent ghost forcedUserG(address, address) returns bool;
persistent ghost vaiDebtG(address) returns uint256;
persistent ghost address vaiTokenG;
persistent ghost liqErrG(address, uint256) returns uint256;
persistent ghost seizeAmtG(address, uint256) returns uint256;
persistent ghost redeemErrG(address, uint256) returns uint256;
persistent ghost redeemOutG(address, uint256) returns uint256;
persistent ghost vaiChargedG(uint256) returns uint256;

ghost mapping(address => mapping(address => uint256)) balG;
/// Collateral vTokens the market added to the Liquidator in this call
ghost mathint seizedG;

function moveCVL(address token, address src, address dst, uint256 amount) returns bool {
    require balG[token][src] >= amount;
    balG[token][src] = assert_uint256(balG[token][src] - amount);
    balG[token][dst] = require_uint256(balG[token][dst] + amount);
    return true;
}

function marketsCVL(address v) returns (bool, uint256, bool) {
    uint256 cf; bool venus;
    return (listedG(v), cf, venus);
}

function addSeized(address coll, uint256 amount) {
    uint256 s = seizeAmtG(coll, amount);
    balG[coll][currentContract] = require_uint256(balG[coll][currentContract] + s);
    seizedG = seizedG + s;
}

function liqCVL(address vToken, uint256 amount, address coll) returns uint256 {
    address u = underlyingG(vToken);
    require balG[u][currentContract] >= amount;
    balG[u][currentContract] = assert_uint256(balG[u][currentContract] - amount);
    balG[u][vToken] = require_uint256(balG[u][vToken] + amount);
    addSeized(coll, amount);
    return liqErrG(vToken, amount);
}

function liqBnbCVL(address coll) {
    uint256 amount;
    addSeized(coll, amount);
}

function liqVaiCVL(uint256 amount, address coll) returns (uint256, uint256) {
    uint256 charged = vaiChargedG(amount);
    // `repayVAIFresh` charges at most the amount (VAIController.spec, repayVAIBounded)
    require charged <= amount;
    require balG[vaiTokenG][currentContract] >= charged;
    balG[vaiTokenG][currentContract] = assert_uint256(balG[vaiTokenG][currentContract] - charged);
    addSeized(coll, amount);
    return (liqErrG(vaiController(), amount), charged);
}

function redeemCVL(address v, uint256 amount) returns uint256 {
    uint256 err = redeemErrG(v, amount);
    if (err == 0) {
        require balG[v][currentContract] >= amount;
        balG[v][currentContract] = assert_uint256(balG[v][currentContract] - amount);
        // vBNB redeems to native BNB (`_reduceBnbReserves`), not to a BEP20 underlying
        if (v != vBnb()) {
            address u = underlyingG(v);
            balG[u][currentContract] = require_uint256(balG[u][currentContract] + redeemOutG(v, amount));
        }
    }
    return err;
}

/* ---------- ghost copy of `pendingRedeem` ---------- */

ghost uint256 prLen {
    init_state axiom prLen == 0;
}
ghost mapping(uint256 => address) prAt;

hook Sload uint256 v currentContract.pendingRedeem.length { require prLen == v; }
hook Sstore currentContract.pendingRedeem.length uint256 v { prLen = v; }
hook Sload address v pendingRedeem[INDEX uint256 i] { require prAt[i] == v; }
hook Sstore pendingRedeem[INDEX uint256 i] address v { prAt[i] = v; }

definition isPending(address v) returns bool = exists uint256 i. i < prLen && prAt[i] == v;

/* ---------- INV-20 ---------- */

/// INV-20: the treasury share is at most 100%
invariant treasuryPercentBounded()
    treasuryPercentMantissa() <= 10^18;

/// INV-20: `pendingRedeem` holds no market twice
invariant pendingRedeemDistinct()
    forall uint256 i. forall uint256 j. (i < prLen && j < prLen && i != j) => prAt[i] != prAt[j];

/* ---------- SP-24 ---------- */

function liqSetup(env e, address vToken, address coll) {
    require e.msg.sender != currentContract && e.msg.sender != protocolShareReserve();
    require coll != currentContract && vToken != currentContract;
    require seizedG == 0;
    requireInvariant treasuryPercentBounded();
    // Safe: every Core pool underlying is a plain BEP20, never a vToken, so no market's underlying is the collateral
    require forall address v. underlyingG(v) != coll;
    // Safe: the same holds for VAI, a plain BEP20 and never a vToken
    require vaiTokenG != coll;
    // Safe: VAI is its own deployed token, neither this contract nor WBNB
    require vaiTokenG != currentContract && vaiTokenG != wBNB();
    // Safe: `pendingRedeem` holds only collateral vTokens, and no underlying (or VAI) is a vToken
    require forall address v. forall uint256 i. i < prLen => underlyingG(v) != prAt[i] && vaiTokenG != prAt[i];
    // Safe: the ProtocolShareReserve is a separate deployed contract, never the Liquidator itself
    require protocolShareReserve() != currentContract;
}

/// SP-24: the caller gets `theirs` = seized minus `ours`, and `ours` is the treasury share of the bonus part only,
/// each step rounded down; on every branch
rule liquidationSplit(env e, address vToken, address borrower, uint256 repay, address coll) {
    liqSetup(e, vToken, coll);
    uint256 caller0 = balG[coll][e.msg.sender];
    uint256 inc = incentiveG(borrower, coll);
    uint256 tp = treasuryPercentMantissa();
    liquidateBorrow(e, vToken, borrower, repay, coll);
    mathint bonus = (seizedG * (inc - 10^18)) / inc;
    mathint ours = (bonus * tp) / 10^18;
    assert balG[coll][e.msg.sender] - caller0 == seizedG - ours;
}

rule liquidationSplitSatisfy(env e, address vToken, address borrower, uint256 repay, address coll, uint8 branch) {
    liqSetup(e, vToken, coll);
    require branch == 0 ? vToken == vBnb() : (branch == 1 ? vToken == vaiController() : (vToken != vBnb() && vToken != vaiController()));
    liquidateBorrow(e, vToken, borrower, repay, coll);
    satisfy seizedG > 0 && branch <= 2;
}

/* ---------- SP-25 ---------- */

/// SP-25: restriction, `msg.value` and forced VAI liquidation checks
rule liquidationGates(env e, address vToken, address borrower, uint256 repay, address coll) {
    bool restricted = liquidationRestricted(borrower);
    bool allowed = allowedLiquidatorsByAccount(borrower, e.msg.sender);
    bool force = forceVAILiquidate();
    bool vaiDebtHigh = vaiDebtG(borrower) >= minLiquidatableVAI();
    liquidateBorrow(e, vToken, borrower, repay, coll);
    assert restricted => allowed;
    assert vToken == vBnb() => e.msg.value == repay;
    assert vToken != vBnb() => e.msg.value == 0;
    assert force && vaiDebtHigh && vToken != vaiController() =>
        forcedG(vToken) || forcedUserG(borrower, vToken) || vaiLiqPausedG;
    assert listedG(coll);
}

/* ---------- SP-26 ---------- */

/// SP-26: on BEP20 debt the Liquidator balance of the debt underlying does not go up; on VAI debt it keeps exactly `repayAmount` minus what `repayVAIFresh` charged
rule debtUnderlyingNotKept(env e, address vToken, address borrower, uint256 repay, address coll) {
    liqSetup(e, vToken, coll);
    require vToken != vBnb();
    address u = vToken == vaiController() ? vaiTokenG : underlyingG(vToken);
    require u != coll && u != e.msg.sender;
    uint256 bal0 = balG[u][currentContract];
    // Pending redeems are swept to ProtocolShareReserve during the call, which empties the list; read it before
    uint256 prLen0 = prLen;
    liquidateBorrow(e, vToken, borrower, repay, coll);
    assert vToken != vaiController() => balG[u][currentContract] <= bal0;
    assert vToken == vaiController() && underlyingG(coll) != u && prLen0 == 0 =>
        balG[u][currentContract] - bal0 == repay - vaiChargedG(repay);
}

/// SP-26: seized collateral stays with the Liquidator only when its redeem failed and the market is in
/// `pendingRedeem`
rule collateralStaysOnlyWhenPending(env e, address vToken, address borrower, uint256 repay, address coll) {
    liqSetup(e, vToken, coll);
    uint256 bal0 = balG[coll][currentContract];
    liquidateBorrow(e, vToken, borrower, repay, coll);
    assert balG[coll][currentContract] > bal0 => isPending(coll);
}

/* ---------- SP-20 ---------- */

definition isAclAdmin(method f) returns bool =
    f.selector == sig:setTreasuryPercent(uint256).selector ||
    f.selector == sig:setMinLiquidatableVAI(uint256).selector ||
    f.selector == sig:setPendingRedeemChunkLength(uint256).selector ||
    f.selector == sig:pauseForceVAILiquidate().selector ||
    f.selector == sig:resumeForceVAILiquidate().selector ||
    f.selector == sig:restrictLiquidation(address).selector ||
    f.selector == sig:unrestrictLiquidation(address).selector ||
    f.selector == sig:addToAllowlist(address, address).selector ||
    f.selector == sig:removeFromAllowlist(address, address).selector;

rule liquidatorAdminAccess(env e, method f, calldataarg args) filtered {
    f -> isAclAdmin(f) || f.selector == sig:setProtocolShareReserve(address).selector
} {
    address owner0 = owner();
    f(e, args);
    assert isAclAdmin(f) => aclAllowedG(e.msg.sender);
    assert !isAclAdmin(f) => e.msg.sender == owner0;
}

rule liquidatorAdminSatisfy(env e, method f, calldataarg args) filtered {
    f -> isAclAdmin(f) || f.selector == sig:setProtocolShareReserve(address).selector
} {
    f@withrevert(e, args);
    satisfy !lastReverted;
}
