import "ComptrollerSetup.spec";

/*
 * Step 15, Comptroller side (FlashLoanFacet): SP-16, the input checks, SP-13 (what the facet asks of each market)
 * and the first part of SP-15 (a nested `executeFlashLoan` from the receiver reverts).
 *
 * Model: each VToken flash call is recorded per market. The receiver call back `executeOperation` tries one nested
 * `executeFlashLoan` with arbitrary arguments (the only Comptroller entry this spec is about), records whether it
 * reverted, and returns an arbitrary result. The VToken side (INV-7, the market's cash and borrows) is
 * VTokenFlashLoan.spec. Loops run at most twice, so a loan here covers at most two markets.
 */

methods {
    function _.calculateFlashLoanFee(uint256 amount) external => feeCVL(calledContract, amount) expect (uint256, uint256);
    function _.transferOutUnderlyingFlashLoan(address to, uint256 amount) external => outCVL(calledContract, amount) expect void;
    function _.transferInUnderlyingFlashLoan(address from, uint256 repay, uint256 totalFee, uint256 protocolFee) external =>
        inCVL(calledContract, repay, totalFee, protocolFee) expect uint256;
    function _.flashLoanDebtPosition(address borrower, uint256 amount) external => debtCVL(calledContract, borrower, amount) expect uint256;
    function _.executeOperation(address[], uint256[], uint256[], address, address, bytes) external => receiverCVL() expect (bool, uint256[]);
    function authorizedFlashLoan(address) external returns (bool) envfree;
}

persistent ghost totalFeeG(address, uint256) returns uint256;
persistent ghost protocolFeeG(address, uint256) returns uint256;
persistent ghost transferredG(address, uint256, uint256, uint256) returns uint256;
persistent ghost debtErrG(address, address, uint256) returns uint256;

/// Per market: amount lent, repay asked, fee passed, and the debt opened (with its borrower)
ghost mapping(address => mathint) lentG;
ghost mapping(address => mathint) repayAskedG;
ghost mapping(address => mathint) feePassedG;
ghost mapping(address => mathint) protocolFeePassedG;
ghost mapping(address => mathint) transferredInG;
ghost mapping(address => mathint) debtOpenedG;
ghost mapping(address => address) debtBorrowerG;
ghost bool nestedTriedG;
ghost bool nestedRevertedG;

function feeCVL(address vToken, uint256 amount) returns (uint256, uint256) {
    return (totalFeeG(vToken, amount), protocolFeeG(vToken, amount));
}

function outCVL(address vToken, uint256 amount) {
    lentG[vToken] = lentG[vToken] + amount;
}

function inCVL(address vToken, uint256 repay, uint256 totalFee, uint256 protocolFee) returns uint256 {
    uint256 got = transferredG(vToken, repay, totalFee, protocolFee);
    // The VToken reverts below the fee (VToken.sol `transferInUnderlyingFlashLoan`), and moves at most `repay`
    require got >= totalFee && got <= repay;
    repayAskedG[vToken] = repayAskedG[vToken] + repay;
    feePassedG[vToken] = totalFee;
    protocolFeePassedG[vToken] = protocolFee;
    transferredInG[vToken] = transferredInG[vToken] + got;
    return got;
}

function debtCVL(address vToken, address borrower, uint256 amount) returns uint256 {
    debtOpenedG[vToken] = debtOpenedG[vToken] + amount;
    debtBorrowerG[vToken] = borrower;
    return debtErrG(vToken, borrower, amount);
}

function receiverCVL() returns (bool, uint256[]) {
    env e2;
    address onBehalf2; address receiver2; address[] vTokens2; uint256[] amounts2; bytes param2;
    nestedTriedG = true;
    executeFlashLoan@withrevert(e2, onBehalf2, receiver2, vTokens2, amounts2, param2);
    nestedRevertedG = lastReverted;
    bool ok; uint256[] repay;
    return (ok, repay);
}

function resetFlash(address v) {
    require lentG[v] == 0 && repayAskedG[v] == 0 && transferredInG[v] == 0 && debtOpenedG[v] == 0;
    require !nestedTriedG && !nestedRevertedG;
}

/* ---------- SP-16 and the input checks ---------- */

/// SP-16: only an authorized sender starts a loan, for itself or for an account that approved it. Item 1: the
/// first market is listed and its amount is nonzero, loans are not paused, and arrays match.
rule flashLoanStartChecks(env e, address onBehalf, address receiver, address[] vTokens, uint256[] amounts, bytes param) {
    bool authorized = authorizedFlashLoan(e.msg.sender);
    bool approved = approvedDelegates(onBehalf, e.msg.sender);
    bool paused = flashLoanPaused();
    bool listed0 = vTokens.length > 0 && marketListed(0, vTokens[0]);
    executeFlashLoan(e, onBehalf, receiver, vTokens, amounts, param);
    assert authorized && (e.msg.sender == onBehalf || approved);
    assert !paused && onBehalf != 0 && receiver != 0;
    assert vTokens.length > 0 && vTokens.length <= 200 && vTokens.length == amounts.length;
    assert listed0 && amounts[0] != 0;
}

rule flashLoanSatisfy(env e, address onBehalf, address receiver, address[] vTokens, uint256[] amounts, bytes param) {
    executeFlashLoan(e, onBehalf, receiver, vTokens, amounts, param);
    satisfy vTokens.length == 1;
}

/* ---------- SP-13 (Comptroller side) ---------- */

/// SP-13: for a one market loan, the facet lends the amount, passes the market's own total and protocol fee for that
/// amount, asks the market to take back at most amount plus fee and at least the fee, and opens debt on `onBehalf`
/// for exactly what was not paid back
rule flashLoanSettlesEachMarket(env e, address onBehalf, address receiver, address[] vTokens, uint256[] amounts, bytes param) {
    require vTokens.length == 1;
    address v = vTokens[0];
    resetFlash(v);
    executeFlashLoan(e, onBehalf, receiver, vTokens, amounts, param);
    mathint fee = feePassedG[v];
    assert lentG[v] == to_mathint(amounts[0]);
    assert fee == to_mathint(totalFeeG(v, amounts[0])) && protocolFeePassedG[v] == to_mathint(protocolFeeG(v, amounts[0]));
    assert repayAskedG[v] <= amounts[0] + fee && repayAskedG[v] >= fee;
    assert debtOpenedG[v] == amounts[0] + fee - transferredInG[v];
    assert debtOpenedG[v] > 0 => debtBorrowerG[v] == onBehalf;
}

/// SP-13 for a two market loan: each market gets its own amount, its own fees and its own debt (so the facet never
/// reuses the first market's fee or amount for the second)
rule flashLoanSettlesTwoMarkets(env e, address onBehalf, address receiver, address[] vTokens, uint256[] amounts, bytes param) {
    require vTokens.length == 2;
    address v0 = vTokens[0];
    address v1 = vTokens[1];
    require v0 != v1; // the same market twice reverts (SP-15)
    resetFlash(v0);
    resetFlash(v1);
    executeFlashLoan(e, onBehalf, receiver, vTokens, amounts, param);
    assert lentG[v0] == to_mathint(amounts[0]) && lentG[v1] == to_mathint(amounts[1]);
    assert feePassedG[v0] == to_mathint(totalFeeG(v0, amounts[0])) && feePassedG[v1] == to_mathint(totalFeeG(v1, amounts[1]));
    assert protocolFeePassedG[v0] == to_mathint(protocolFeeG(v0, amounts[0])) &&
        protocolFeePassedG[v1] == to_mathint(protocolFeeG(v1, amounts[1]));
    assert debtOpenedG[v0] == amounts[0] + feePassedG[v0] - transferredInG[v0];
    assert debtOpenedG[v1] == amounts[1] + feePassedG[v1] - transferredInG[v1];
    assert debtOpenedG[v1] > 0 => debtBorrowerG[v1] == onBehalf;
}

rule flashLoanSettlesTwoMarketsSatisfy(env e, address onBehalf, address receiver, address[] vTokens, uint256[] amounts, bytes param) {
    require vTokens.length == 2;
    executeFlashLoan(e, onBehalf, receiver, vTokens, amounts, param);
    satisfy vTokens[0] != vTokens[1] && amounts[0] > 0 && amounts[1] > 0;
}

/* ---------- SP-15 (first part) ---------- */

/// SP-15: a nested `executeFlashLoan` from the receiver reverts on the facet's transient guard
rule nestedFlashLoanReverts(env e, address onBehalf, address receiver, address[] vTokens, uint256[] amounts, bytes param) {
    require !nestedTriedG && !nestedRevertedG;
    executeFlashLoan(e, onBehalf, receiver, vTokens, amounts, param);
    assert nestedTriedG => nestedRevertedG;
}
