import "OracleSummaries.spec";

/*
 * Step 17 item 3: MoveDebtDelegate, SP-37, and the access part of SP-20.
 * Summaries: underlying balances are ghosts and `transfer`/`transferFrom` move exactly; `approve` NONDET.
 * `repayBorrowBehalf` lowers the borrower's ghost debt by at most the amount and takes that much underlying;
 * `borrowBehalf` records the amount, adds a ghost amount of underlying to this contract and returns a ghost error;
 * `borrowBalanceCurrent` reads the ghost debt; prices come from OracleSummaries `spotPriceG`. `comptroller()` is one
 * ghost per vToken.
 */

methods {
    function _.balanceOf(address a) external => balG[calledContract][a] expect uint256;
    function _.transfer(address dst, uint256 amount) external => moveCVL(calledContract, currentContract, dst, amount) expect bool;
    function _.transferFrom(address src, address dst, uint256 amount) external => moveCVL(calledContract, src, dst, amount) expect bool;
    function _.approve(address, uint256) external => NONDET;
    function _.allowance(address, address) external => NONDET;
    function _.underlying() external => underlyingG(calledContract) expect address;
    function _.comptroller() external => comptrollerG(calledContract) expect address;
    function _.oracle() external => NONDET;
    function _.borrowBalanceCurrent(address b) external => debtG[calledContract][b] expect uint256;
    function _.repayBorrowBehalf(address b, uint256 amount) external => repayCVL(calledContract, b, amount) expect uint256;
    function _.borrowBehalf(address b, uint256 amount) external => borrowCVL(calledContract, b, amount) expect uint256;

    function borrowAllowed(address) external returns (bool) envfree;
    function repaymentAllowed(address, address) external returns (bool) envfree;
    function newBorrower() external returns (address) envfree;
    function owner() external returns (address) envfree;
}

persistent ghost underlyingG(address) returns address;
persistent ghost comptrollerG(address) returns address;
persistent ghost repaidG(address, address, uint256) returns uint256;
persistent ghost repayErrG(address, uint256) returns uint256;
persistent ghost borrowErrG(address, uint256) returns uint256;
persistent ghost borrowOutG(address, uint256) returns uint256;

ghost mapping(address => mapping(address => uint256)) balG;
ghost mapping(address => mapping(address => uint256)) debtG;
ghost mathint borrowedAmountG;
ghost address borrowedForG;

function moveCVL(address token, address src, address dst, uint256 amount) returns bool {
    require balG[token][src] >= amount;
    balG[token][src] = assert_uint256(balG[token][src] - amount);
    balG[token][dst] = require_uint256(balG[token][dst] + amount);
    return true;
}

function repayCVL(address v, address b, uint256 amount) returns uint256 {
    uint256 r = repaidG(v, b, amount);
    // The VToken lowers the debt by at most the amount and the debt (VTokenAccounting.spec)
    require r <= amount && r <= debtG[v][b];
    debtG[v][b] = assert_uint256(debtG[v][b] - r);
    moveCVL(underlyingG(v), currentContract, v, r);
    return repayErrG(v, amount);
}

function borrowCVL(address v, address b, uint256 amount) returns uint256 {
    borrowedAmountG = amount;
    borrowedForG = b;
    address u = underlyingG(v);
    balG[u][currentContract] = require_uint256(balG[u][currentContract] + borrowOutG(v, amount));
    return borrowErrG(v, amount);
}

/// SP-37: `moveDebt` needs an allowed borrow market and an allowed borrower (by address or `ANY_USER`)
rule moveDebtGates(env e, address vRepay, address borrower, uint256 amount, address vBorrow) {
    bool canBorrow = borrowAllowed(vBorrow);
    bool canRepay = repaymentAllowed(vRepay, 1) || repaymentAllowed(vRepay, borrower);
    moveDebt(e, vRepay, borrower, amount, vBorrow);
    assert canBorrow && canRepay;
}

/// SP-37: the new debt is opened for `newBorrower` and is worth at most the debt repaid, at spot prices
rule newDebtWorthAtMostRepaid(env e, address vRepay, address borrower, uint256 amount, address vBorrow) {
    require borrowedAmountG == 0;
    uint256 debt0 = debtG[vRepay][borrower];
    moveDebt(e, vRepay, borrower, amount, vBorrow);
    mathint repaid = debt0 - debtG[vRepay][borrower];
    assert borrowedForG == newBorrower();
    assert borrowedAmountG * spotPriceG[vBorrow] <= repaid * spotPriceG[vRepay];
}

/// SP-37: the borrowed funds go only to the caller
rule borrowedFundsToCaller(env e, address vRepay, address borrower, uint256 amount, address vBorrow) {
    address u = underlyingG(vBorrow);
    require e.msg.sender != currentContract;
    require u != underlyingG(vRepay);
    uint256 own0 = balG[u][currentContract];
    uint256 caller0 = balG[u][e.msg.sender];
    moveDebt(e, vRepay, borrower, amount, vBorrow);
    assert balG[u][currentContract] == own0;
    assert balG[u][e.msg.sender] - caller0 == to_mathint(borrowOutG(vBorrow, assert_uint256(borrowedAmountG)));
}

rule moveDebtSatisfy(env e, address vRepay, address borrower, uint256 amount, address vBorrow) {
    moveDebt(e, vRepay, borrower, amount, vBorrow);
    satisfy borrowedAmountG > 0;
}

/// SP-20: owner functions
rule moveDebtOwnerOnly(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:setBorrowAllowed(address, bool).selector ||
         f.selector == sig:setRepaymentAllowed(address, address, bool).selector ||
         f.selector == sig:sweepTokens(address).selector
} {
    address owner0 = owner();
    f(e, args);
    assert e.msg.sender == owner0;
}
