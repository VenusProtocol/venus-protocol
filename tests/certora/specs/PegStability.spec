import "OracleSummaries.spec";

/*
 * Step 14: PegStability. SP-38, SP-39, SP-40, INV-23, the preview functions and SP-20. INV-24 is not in the
 * Certora list. SP-40's link to VAIController `mintCap` holds because `mintVAI` reads `VAI.totalSupply()`
 * (VAIController.sol:122), which counts VAI minted here; it is a code fact, not a rule.
 *
 * Summaries and why each is safe:
 * - Stable token: balances are ghosts; `transferFrom` delivers the amount minus any fee in [0, amount], so one run
 *   covers a standard token and a fee-on-transfer token (the plan asks for both models). `transfer` moves exactly.
 * - VAI: balances and supply are ghosts; `mint`, `burn` and `transferFrom` move exactly. Over-balance moves are not
 *   modelled (the real tokens revert the whole call).
 * - Oracle: `getPrice` from OracleSummaries; `updateAssetPrice` NONDET.
 * `initialize` is left out of the invariant: it runs once through the proxy.
 */

methods {
    function _.updateAssetPrice(address) external => NONDET;
    function _.balanceOf(address a) external => balG[calledContract][a] expect uint256;
    function _.transferFrom(address src, address dst, uint256 amount) external => transferFromCVL(calledContract, src, dst, amount) expect bool;
    function _.transfer(address dst, uint256 amount) external => moveCVL(calledContract, currentContract, dst, amount) expect bool;
    function _.mint(address usr, uint256 amount) external => mintCVL(calledContract, usr, amount) expect void;
    function _.burn(address usr, uint256 amount) external => burnCVL(calledContract, usr, amount) expect void;
    function _.isAllowedToCall(address caller, string) external => aclAllowedG(caller) expect bool;

    function vaiMinted() external returns (uint256) envfree;
    function vaiMintCap() external returns (uint256) envfree;
    function feeIn() external returns (uint256) envfree;
    function feeOut() external returns (uint256) envfree;
    function isPaused() external returns (bool) envfree;
    function venusTreasury() external returns (address) envfree;
    function ONE_DOLLAR() external returns (uint256) envfree;
    function VAI() external returns (address) envfree;
    function STABLE_TOKEN_ADDRESS() external returns (address) envfree;
}

persistent ghost aclAllowedG(address) returns bool;
persistent ghost address stableG;
/// Fee the stable token keeps on a transfer (0 for a standard token)
persistent ghost transferFeeG(address, address, uint256) returns uint256;

ghost mapping(address => mapping(address => uint256)) balG;
ghost mapping(address => uint256) supplyG;

function transferFromCVL(address token, address src, address dst, uint256 amount) returns bool {
    uint256 fee = token == stableG ? transferFeeG(src, dst, amount) : 0;
    require fee <= amount;
    require balG[token][src] >= amount;
    balG[token][src] = assert_uint256(balG[token][src] - amount);
    balG[token][dst] = require_uint256(balG[token][dst] + amount - fee);
    return true;
}

function moveCVL(address token, address src, address dst, uint256 amount) returns bool {
    require balG[token][src] >= amount;
    balG[token][src] = assert_uint256(balG[token][src] - amount);
    balG[token][dst] = require_uint256(balG[token][dst] + amount);
    return true;
}

function mintCVL(address token, address usr, uint256 amount) {
    supplyG[token] = require_uint256(supplyG[token] + amount);
    balG[token][usr] = require_uint256(balG[token][usr] + amount);
}

function burnCVL(address token, address usr, uint256 amount) {
    require balG[token][usr] >= amount && supplyG[token] >= amount;
    balG[token][usr] = assert_uint256(balG[token][usr] - amount);
    supplyG[token] = assert_uint256(supplyG[token] - amount);
}

function setup(env e) {
    require stableG == STABLE_TOKEN_ADDRESS();
    require stableG != VAI();
    require e.msg.sender != currentContract;
}

definition minUint(mathint a, mathint b) returns mathint = a < b ? a : b;
definition maxUint(mathint a, mathint b) returns mathint = a > b ? a : b;

/* ---------- SP-38 and INV-23 (swap in) ---------- */

/// SP-38: the credit is the stable amount actually received, at the lower of $1 and the oracle price, rounded
/// down; receiver plus treasury get exactly the credit; the fee is `feeIn` basis points of it. INV-23: `vaiMinted`
/// rises by the credit and stays within the cap.
rule swapInCreditsReceived(env e, address receiver, uint256 amount) {
    setup(e);
    address vai = VAI();
    address treasury = venusTreasury();
    require receiver != treasury;
    uint256 stable0 = balG[stableG][currentContract];
    uint256 recv0 = balG[vai][receiver];
    uint256 treas0 = balG[vai][treasury];
    uint256 minted0 = vaiMinted();
    uint256 fee = feeIn();
    uint256 vaiOut = swapStableForVAI(e, receiver, amount);
    mathint received = balG[stableG][currentContract] - stable0;
    mathint price = minUint(assetPriceG[stableG], ONE_DOLLAR());
    mathint credit = (received * price) / 10^18;
    mathint feeAmount = fee == 0 ? 0 : (credit * fee) / 10000;
    assert (balG[vai][receiver] - recv0) + (balG[vai][treasury] - treas0) == credit;
    assert balG[vai][treasury] - treas0 == feeAmount && to_mathint(vaiOut) == credit - feeAmount;
    assert vaiMinted() - minted0 == credit && vaiMinted() <= vaiMintCap();
}

rule swapInSatisfy(env e, address receiver, uint256 amount) {
    setup(e);
    swapStableForVAI(e, receiver, amount);
    satisfy vaiMinted() > 0;
}

/* ---------- SP-39 and INV-23 (swap out) ---------- */

/// SP-39: the caller burns the stable amount valued at the higher of $1 and the oracle price, pays the `feeOut` fee
/// to the treasury, and the call reverts when the burn would exceed `vaiMinted`
rule swapOutChargesCaller(env e, address receiver, uint256 amount) {
    setup(e);
    address vai = VAI();
    address treasury = venusTreasury();
    require e.msg.sender != treasury;
    uint256 caller0 = balG[vai][e.msg.sender];
    uint256 treas0 = balG[vai][treasury];
    uint256 minted0 = vaiMinted();
    uint256 fee = feeOut();
    uint256 burnt = swapVAIForStable(e, receiver, amount);
    mathint price = maxUint(assetPriceG[stableG], ONE_DOLLAR());
    mathint value = (amount * price) / 10^18;
    mathint feeAmount = fee == 0 ? 0 : (value * fee) / 10000;
    assert to_mathint(burnt) == value;
    assert caller0 - balG[vai][e.msg.sender] == value + feeAmount;
    assert balG[vai][treasury] - treas0 == feeAmount;
    assert minted0 - vaiMinted() == value && value <= to_mathint(minted0);
}

rule swapOutSatisfy(env e, address receiver, uint256 amount) {
    setup(e);
    uint256 minted0 = vaiMinted();
    swapVAIForStable(e, receiver, amount);
    satisfy vaiMinted() < minted0;
}

/// INV-23: `vaiMinted` changes only in the two swaps
rule vaiMintedChangesOnlyInSwaps(env e, method f, calldataarg args) filtered { f -> !f.isView } {
    uint256 minted0 = vaiMinted();
    f(e, args);
    assert vaiMinted() != minted0 =>
        f.selector == sig:swapStableForVAI(address, uint256).selector ||
        f.selector == sig:swapVAIForStable(address, uint256).selector;
}

/* ---------- SP-40 ---------- */

/// SP-40: while paused, both swaps revert
rule swapsRevertWhenPaused(env e, address receiver, uint256 amount, bool which) {
    require isPaused();
    if (which) {
        swapStableForVAI@withrevert(e, receiver, amount);
    } else {
        swapVAIForStable@withrevert(e, receiver, amount);
    }
    assert lastReverted;
}

/// SP-40: a nonzero fee that would round to zero reverts instead of being skipped
rule tinyFeeReverts(env e, address receiver, uint256 amount) {
    setup(e);
    uint256 fee = feeOut();
    mathint price = maxUint(assetPriceG[stableG], ONE_DOLLAR());
    mathint value = (amount * price) / 10^18;
    require fee != 0 && value * fee < 10000;
    swapVAIForStable@withrevert(e, receiver, amount);
    assert lastReverted;
}

/// SP-40: both fees stay below 10000 basis points
invariant feesBelowDivisor()
    feeIn() < 10000 && feeOut() < 10000
    filtered { f -> f.selector != sig:initialize(address, address, address, uint256, uint256, uint256).selector }

/* ---------- item 5: previews ---------- */

/// Item 5: for a standard stable token, the previews return what the swaps return or charge
rule previewInMatchesSwap(env e, address receiver, uint256 amount) {
    setup(e);
    require transferFeeG(e.msg.sender, currentContract, amount) == 0;
    uint256 preview = previewSwapStableForVAI(e, amount);
    uint256 out = swapStableForVAI(e, receiver, amount);
    assert preview == out;
}

rule previewOutMatchesSwap(env e, address receiver, uint256 amount) {
    setup(e);
    address vai = VAI();
    require e.msg.sender != venusTreasury();
    uint256 preview = previewSwapVAIForStable(e, amount);
    uint256 caller0 = balG[vai][e.msg.sender];
    swapVAIForStable(e, receiver, amount);
    assert to_mathint(preview) == caller0 - balG[vai][e.msg.sender];
}

/* ---------- item 6: SP-20 ---------- */

definition isPsmAdmin(method f) returns bool =
    f.selector == sig:pause().selector || f.selector == sig:resume().selector ||
    f.selector == sig:setFeeIn(uint256).selector || f.selector == sig:setFeeOut(uint256).selector ||
    f.selector == sig:setVAIMintCap(uint256).selector || f.selector == sig:setVenusTreasury(address).selector ||
    f.selector == sig:setOracle(address).selector;

rule psmAdminNeedsAcl(env e, method f, calldataarg args) filtered { f -> isPsmAdmin(f) } {
    f(e, args);
    assert aclAllowedG(e.msg.sender);
}

rule psmAdminSatisfy(env e, method f, calldataarg args) filtered { f -> isPsmAdmin(f) } {
    f@withrevert(e, args);
    satisfy !lastReverted;
}
