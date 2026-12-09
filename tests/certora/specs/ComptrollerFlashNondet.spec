/*
 * Flash loan calls as NONDET, for the Comptroller specs that are not about flash loans (Steps 6, 7, 9, 10). They do
 * not call back into the Comptroller here; the receiver call back is modelled in ComptrollerFlashLoan.spec.
 */

methods {
    function _.calculateFlashLoanFee(uint256) external => NONDET;
    function _.transferOutUnderlyingFlashLoan(address, uint256) external => NONDET;
    function _.transferInUnderlyingFlashLoan(address, uint256, uint256, uint256) external => NONDET;
    function _.flashLoanDebtPosition(address, uint256) external => NONDET;
    function _.executeOperation(address[], uint256[], uint256[], address, address, bytes) external => NONDET;
}
