import "VTokenSetup.spec";

/*
 * Step 15, VToken side: INV-7, SP-13 (the market's cash and borrows over one loan), SP-15 (the same market twice in
 * one loan), and partial repayment.
 * The calls are made as the Comptroller makes them: `transferOutUnderlyingFlashLoan`, then
 * `transferInUnderlyingFlashLoan`, then `flashLoanDebtPosition` for any unpaid part. Actions taken inside the
 * receiver call back are left out (plan SP-13). Reentry from the receiver call back is not proved in either spec.
 */

/// INV-7: no function except `transferOutUnderlyingFlashLoan` starts a loan, and `transferInUnderlyingFlashLoan`
/// always ends one
rule flashLoanAmountOnlyDuringLoan(env e, method f, calldataarg args) filtered { f -> !f.isView } {
    uint256 before = flashLoanAmount();
    f(e, args);
    assert before == 0 && flashLoanAmount() != 0 => f.selector == sig:transferOutUnderlyingFlashLoan(address, uint256).selector;
    assert f.selector == sig:transferInUnderlyingFlashLoan(address, uint256, uint256, uint256).selector => flashLoanAmount() == 0;
}

/// SP-15: lending the same market twice in one loan reverts with `FlashLoanAlreadyActive`
rule secondLoanOnSameMarketReverts(env e, address to, uint256 amount) {
    require flashLoanAmount() > 0;
    transferOutUnderlyingFlashLoan@withrevert(e, to, amount);
    assert lastReverted;
}

/// SP-13: with interest already accrued in this block, over one loan, cash plus borrows rises by exactly the fee minus the protocol
/// part, whether the receiver repays in full or in part (the unpaid part becomes the borrower's debt)
rule loanAddsSupplierFeeOnly(env e, address receiver, address onBehalf, uint256 amount, uint256 repay, uint256 totalFee, uint256 protocolFee) {
    require e.msg.sender == comptroller();
    require flashLoanAmount() == 0;
    require accrualBlockNumber() == e.block.number;
    require receiver != currentContract && onBehalf != currentContract;
    require receiver != psr;
    transferOutUnderlyingFlashLoan(e, receiver, amount);
    mathint cash0 = internalCash() + amount;
    mathint borrows0 = totalBorrows();
    require repay <= amount + totalFee && repay >= totalFee;
    uint256 got = transferInUnderlyingFlashLoan(e, receiver, repay, totalFee, protocolFee);
    mathint unpaid = amount + totalFee - got;
    if (unpaid > 0) {
        flashLoanDebtPosition(e, onBehalf, assert_uint256(unpaid));
    }
    assert internalCash() + totalBorrows() == cash0 + borrows0 + totalFee - protocolFee;
    assert flashLoanAmount() == 0;
}

rule partialRepaySatisfy(env e, address receiver, address onBehalf, uint256 amount, uint256 repay, uint256 totalFee, uint256 protocolFee) {
    require e.msg.sender == comptroller();
    transferOutUnderlyingFlashLoan(e, receiver, amount);
    uint256 got = transferInUnderlyingFlashLoan(e, receiver, repay, totalFee, protocolFee);
    satisfy got < amount + totalFee && got >= totalFee;
}
