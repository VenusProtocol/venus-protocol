/*
 * Step 17 item 2: BStockLiquidator, SP-36, and the access part of SP-20.
 * Summaries:
 * - Token `approve` records the allowance per (token, spender) in a ghost (`forceApprove` calls `approve`);
 *   balances are ghosts; `transfer` moves exactly.
 * - Router calls (`router.call(data)`) and every other unresolved call are HAVOC_ECF: any token balance may
 *   change (a swap), but not this contract's storage. A router cannot re-enter: `liquidate` and `flashLiquidate`
 *   are nonReentrant and `executeOperation` checks its caller. Allowances and the call records are persistent
 *   ghosts: only this contract sets its own approvals, and a router spending one only lowers it, so keeping the
 *   value is at least as strict for "none is left set".
 * - Liquidator `liquidateBorrow`, vToken `liquidateBorrow`, `redeem` and `executeFlashLoan` are NONDET apart from
 *   recording the Core path; the Comptroller views answer from ghosts.
 * Not proved here: that the flash repayment approval is used up exactly by the Comptroller's pull (needs
 * FlashLoanFacet and `VBep20.doTransferIn` in one scene; plan SP-36). The rule checks it is set to exactly
 * amount plus premium and that every other approval is zero.
 */

methods {
    function _.approve(address spender, uint256 amount) external => approveCVL(calledContract, spender, amount) expect bool;
    function _.allowance(address o, address s) external => allowG[calledContract][s] expect uint256;
    function _.balanceOf(address a) external => balG[calledContract][a] expect uint256;
    function _.transfer(address dst, uint256 amount) external => moveCVL(calledContract, currentContract, dst, amount) expect bool;
    function _.underlying() external => underlyingG(calledContract) expect address;
    function _.comptroller() external => poolOfG(calledContract) expect address;
    function _.vaiController() external => vaiCtrlG expect address;
    function _.getVAIAddress() external => vaiTokenG expect address;
    function _.liquidatorContract() external => gateG expect address;
    function _.liquidateBorrow(address, address, uint256, address) external => gateCVL(calledContract) expect void;
    function _.liquidateBorrow(address, uint256, address) external => NONDET;
    function _.redeem(uint256) external => NONDET;
    function _.withdraw(uint256) external => NONDET;
    function _.executeFlashLoan(address, address, address[], uint256[], bytes) external => NONDET;
    unresolved external in _._ => DISPATCH [] default HAVOC_ECF;

    function comptroller() external returns (address) envfree;
    function vBNB() external returns (address) envfree;
    function wbnb() external returns (address) envfree;
    function owner() external returns (address) envfree;
    function isOperator(address) external returns (bool) envfree;
}

persistent ghost underlyingG(address) returns address;
persistent ghost poolOfG(address) returns address;
persistent ghost address vaiCtrlG;
persistent ghost address vaiTokenG;
persistent ghost address gateG;

persistent ghost mapping(address => mapping(address => uint256)) allowG;
ghost mapping(address => mapping(address => uint256)) balG;
/// Allowances set to a nonzero value during the call
persistent ghost mapping(address => mapping(address => bool)) touchedG;
persistent ghost bool gateCalledG;
persistent ghost address gateCalleeG;

function approveCVL(address token, address spender, uint256 amount) returns bool {
    allowG[token][spender] = amount;
    if (amount != 0) {
        touchedG[token][spender] = true;
    }
    return true;
}

function moveCVL(address token, address src, address dst, uint256 amount) returns bool {
    require balG[token][src] >= amount;
    balG[token][src] = assert_uint256(balG[token][src] - amount);
    balG[token][dst] = require_uint256(balG[token][dst] + amount);
    return true;
}

function gateCVL(address callee) {
    gateCalledG = true;
    gateCalleeG = callee;
}

function cleanStart() {
    // Safe: the ghosts start the transaction clean
    require forall address t. forall address s. !touchedG[t][s];
    require !gateCalledG;
}

/// SP-36: only the owner or an operator starts a liquidation
rule liquidationOnlyOperator(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:liquidate(IBStockLiquidator.LiquidationParams).selector ||
         f.selector == sig:flashLiquidate(IBStockLiquidator.LiquidationParams).selector
} {
    address owner0 = owner();
    bool op = isOperator(e.msg.sender);
    f(e, args);
    assert e.msg.sender == owner0 || op;
}

/// SP-36: a direct liquidation leaves no approval set, and a Core liquidation goes through `liquidatorContract`
rule liquidateLeavesNoApproval(env e, IBStockLiquidator.LiquidationParams params, address t, address s) {
    cleanStart();
    liquidate(e, params);
    assert touchedG[t][s] => allowG[t][s] == 0;
    assert poolOfG(params.vBStock) == comptroller() => gateCalledG && gateCalleeG == gateG;
}

rule liquidateSatisfy(env e, IBStockLiquidator.LiquidationParams params) {
    cleanStart();
    liquidate(e, params);
    satisfy gateCalledG;
}

/// The approval assert above is reached: some liquidation sets a nonzero approval during the call
rule liquidateApprovalSatisfy(env e, IBStockLiquidator.LiquidationParams params, address t, address s) {
    cleanStart();
    liquidate(e, params);
    satisfy touchedG[t][s];
}

/// SP-36: `executeOperation` runs only for the Comptroller with this contract as initiator; it asks to repay
/// amount plus premium in full, and the only approval left set is that repayment, to the flashed market
rule executeOperationChecks(env e, address[] vTokens, uint256[] amounts, uint256[] premiums, address initiator,
                            address onBehalf, bytes param, address t, address s) {
    cleanStart();
    bool ok; uint256[] repay;
    ok, repay = executeOperation(e, vTokens, amounts, premiums, initiator, onBehalf, param);
    assert e.msg.sender == comptroller() && initiator == currentContract;
    assert ok && to_mathint(repay[0]) == amounts[0] + premiums[0];
    assert touchedG[t][s] && allowG[t][s] != 0 => s == vTokens[0] && allowG[t][s] == repay[0];
}

rule executeOperationSatisfy(env e, address[] vTokens, uint256[] amounts, uint256[] premiums, address initiator,
                             address onBehalf, bytes param) {
    cleanStart();
    executeOperation(e, vTokens, amounts, premiums, initiator, onBehalf, param);
    satisfy gateCalledG;
}

/// The approval assert above is reached: some call back sets a nonzero approval
rule executeOperationApprovalSatisfy(env e, address[] vTokens, uint256[] amounts, uint256[] premiums,
                                     address initiator, address onBehalf, bytes param, address t, address s) {
    cleanStart();
    executeOperation(e, vTokens, amounts, premiums, initiator, onBehalf, param);
    satisfy touchedG[t][s];
}

/// SP-20: owner functions
rule bstockOwnerOnly(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:setOperator(address, bool).selector ||
         f.selector == sig:setRouter(address, bool).selector ||
         f.selector == sig:setRouterSpender(address, address).selector ||
         f.selector == sig:setPoolRegistry(address).selector ||
         f.selector == sig:setCoreFlashSource(address, address).selector ||
         f.selector == sig:sweep(address, address, uint256).selector ||
         f.selector == sig:sweepNative(address, uint256).selector
} {
    address owner0 = owner();
    f(e, args);
    assert e.msg.sender == owner0;
}
