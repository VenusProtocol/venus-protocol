/*
 * Step 5, item 3 (and Step 13, item 7 for `VAIUnitroller`): INV-22 for the Unitroller, and that its admin moves only in two
 * steps. The fallback is left out: it runs the implementation's code by `delegatecall` in this storage, and no
 * implementation function writes these four slots (the Diamond and its facets; checked by grep). That is checked by reading the code, not proved here.
 */

methods {
    function admin() external returns (address) envfree;
    function pendingAdmin() external returns (address) envfree;
    function comptrollerImplementation() external returns (address) envfree;
    function pendingComptrollerImplementation() external returns (address) envfree;
}

definition notFallback(method f) returns bool = !f.isFallback && !f.isView;

/// INV-22: the implementation changes only through `_acceptImplementation`, called by the pending implementation
/// the admin set
rule implementationChangesOnlyByAccept(env e, method f, calldataarg args) filtered { f -> notFallback(f) } {
    address impl0 = comptrollerImplementation();
    address pending0 = pendingComptrollerImplementation();
    f(e, args);
    assert comptrollerImplementation() != impl0 =>
        f.selector == sig:_acceptImplementation().selector && e.msg.sender == pending0 && comptrollerImplementation() == pending0;
}

rule implementationChangesSatisfy(env e) {
    address impl0 = comptrollerImplementation();
    _acceptImplementation(e);
    satisfy comptrollerImplementation() != impl0;
}

/// INV-22: only the admin sets the pending implementation; accepting it clears it
rule pendingImplementationOnlyAdmin(env e, method f, calldataarg args) filtered { f -> notFallback(f) } {
    address pending0 = pendingComptrollerImplementation();
    address admin0 = admin();
    f(e, args);
    assert pendingComptrollerImplementation() != pending0 =>
        e.msg.sender == admin0 || (f.selector == sig:_acceptImplementation().selector && pendingComptrollerImplementation() == 0);
}

rule pendingImplementationSatisfy(env e, address p) {
    address pending0 = pendingComptrollerImplementation();
    _setPendingImplementation(e, p);
    satisfy pendingComptrollerImplementation() != pending0;
}

/// Two-step admin: `admin` changes only through `_acceptAdmin` by the pending admin, and only the admin sets the
/// pending admin
rule adminMovesInTwoSteps(env e, method f, calldataarg args) filtered { f -> notFallback(f) } {
    address admin0 = admin();
    address pending0 = pendingAdmin();
    f(e, args);
    assert admin() != admin0 =>
        f.selector == sig:_acceptAdmin().selector && e.msg.sender == pending0 && admin() == pending0;
    assert pendingAdmin() != pending0 =>
        e.msg.sender == admin0 || (f.selector == sig:_acceptAdmin().selector && pendingAdmin() == 0);
}

rule adminMovesSatisfy(env e) {
    address admin0 = admin();
    _acceptAdmin(e);
    satisfy admin() != admin0;
}
