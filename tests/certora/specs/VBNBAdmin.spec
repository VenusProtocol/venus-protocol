/*
 * Step 17 item 1: VBNBAdmin, SP-35, and the access part of SP-20 for its owner functions.
 * Summaries: WBNB balances are ghosts and `transfer` moves exactly; `deposit` adds a ghost amount of WBNB (the
 * BNB side is out of the token model, so "all the BNB" is shown only through the WBNB it becomes);
 * vBNB `_reduceReserves`, `_setInterestRateModel`, `comptroller` and `updateAssetsState` answer from ghosts or are
 * NONDET. The fallback's forwarded call is NONDET: vBNB cannot change this contract's storage.
 */

methods {
    function _.balanceOf(address a) external => balG[calledContract][a] expect uint256;
    function _.transfer(address dst, uint256 amount) external => moveCVL(calledContract, currentContract, dst, amount) expect bool;
    function _.deposit() external => depositCVL(calledContract) expect void;
    function _._reduceReserves(uint256) external => NONDET;
    function _._setInterestRateModel(address) external => NONDET;
    function _.comptroller() external => NONDET;
    function _.updateAssetsState(address, address, uint8) external => NONDET;
    function _.isAllowedToCall(address caller, string) external => aclAllowedG(caller) expect bool;
    unresolved external in _._ => DISPATCH [] default NONDET;

    function WBNB() external returns (address) envfree;
    function vBNB() external returns (address) envfree;
    function protocolShareReserve() external returns (address) envfree;
    function owner() external returns (address) envfree;
}

persistent ghost aclAllowedG(address) returns bool;
persistent ghost uint256 wrappedG;
ghost mapping(address => mapping(address => uint256)) balG;

function moveCVL(address token, address src, address dst, uint256 amount) returns bool {
    require balG[token][src] >= amount;
    balG[token][src] = assert_uint256(balG[token][src] - amount);
    balG[token][dst] = require_uint256(balG[token][dst] + amount);
    return true;
}

function depositCVL(address token) {
    balG[token][currentContract] = require_uint256(balG[token][currentContract] + wrappedG);
}

/// SP-35: `reduceReserves` leaves no WBNB here; ProtocolShareReserve gets all of it, including WBNB held before
rule reduceReservesSendsAll(env e, uint256 amount) {
    address w = WBNB();
    address psr = protocolShareReserve();
    require psr != currentContract;
    uint256 own0 = balG[w][currentContract];
    uint256 psr0 = balG[w][psr];
    reduceReserves(e, amount);
    assert balG[w][currentContract] == 0;
    assert balG[w][psr] - psr0 == own0 + wrappedG;
}

rule reduceReservesSatisfy(env e, uint256 amount) {
    reduceReserves(e, amount);
    satisfy balG[WBNB()][protocolShareReserve()] > 0;
}

/// SP-35: the fallback forwards only for the owner; plain BNB comes in only from vBNB
rule fallbackAndReceiveGated(env e, method f, calldataarg args) filtered { f -> f.isFallback } {
    address owner0 = owner();
    f@withrevert(e, args);
    assert !lastReverted => e.msg.sender == owner0 || e.msg.sender == vBNB();
}

/// SP-35 and SP-20: `setInterestRateModel` needs the Access Control Manager; `setProtocolShareReserve` the owner
rule vbnbAdminAccess(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:setInterestRateModel(address).selector || f.selector == sig:setProtocolShareReserve(address).selector
} {
    address owner0 = owner();
    f(e, args);
    assert f.selector == sig:setInterestRateModel(address).selector => aclAllowedG(e.msg.sender);
    assert f.selector == sig:setProtocolShareReserve(address).selector => e.msg.sender == owner0;
}

rule vbnbAdminSatisfy(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:setInterestRateModel(address).selector || f.selector == sig:setProtocolShareReserve(address).selector
} {
    f@withrevert(e, args);
    satisfy !lastReverted;
}
