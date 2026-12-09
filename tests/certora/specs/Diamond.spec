/*
 * Step 5, item 4: the Diamond selector table. INV-21, INV-22 (the table changes only through `diamondCut` by the
 * admin), `diamondCut` access, and the fallback reverting for a selector with no facet.
 *
 * The fallback is left out of the parametric checks: it runs a facet's code by `delegatecall` in this storage, and no
 * facet writes the selector table (`_selectorToFacetAndPosition`, `_facetFunctionSelectors`, `_facetAddresses` are
 * written only in Diamond.sol; checked by grep, not proved here).
 */

methods {
    function admin() external returns (address) envfree;
    function facetPosition(address) external returns (uint256) envfree;

    // `_become` calls the Unitroller; it cannot touch this contract's storage. The Unitroller admin is a ghost per
    // Unitroller so a rule can name it.
    function _.admin() external => unitrollerAdminG[calledContract] expect address;
    unresolved external in _._ => DISPATCH [] default NONDET;
}

persistent ghost mapping(address => address) unitrollerAdminG;

/* ---------- ghost copy of the selector table ---------- */

/// selector => facet, and position in that facet's selector list
persistent ghost mapping(bytes4 => address) selFacet {
    init_state axiom forall bytes4 s. selFacet[s] == 0;
}
persistent ghost mapping(bytes4 => uint256) selPos {
    init_state axiom forall bytes4 s. selPos[s] == 0;
}
/// facet => its selector list (length and entries) and its position in `_facetAddresses`
persistent ghost mapping(address => uint256) fsLen {
    init_state axiom forall address f. fsLen[f] == 0;
}
persistent ghost mapping(address => mapping(uint256 => bytes4)) fsAt;
persistent ghost mapping(address => uint256) facetPos {
    init_state axiom forall address f. facetPos[f] == 0;
}
/// `_facetAddresses` (length and entries)
persistent ghost uint256 faLen {
    init_state axiom faLen == 0;
}
persistent ghost mapping(uint256 => address) faAt;

hook Sload address v _selectorToFacetAndPosition[KEY bytes4 s].facetAddress {
    require selFacet[s] == v;
    // Records the facet the fallback looks up (see `fallbackRevertsWithoutFacet`)
    if (!lookedUp) {
        lookedUp = true;
        lookedUpFacet = v;
    }
}
hook Sstore _selectorToFacetAndPosition[KEY bytes4 s].facetAddress address v {
    selFacet[s] = v;
}
hook Sload uint96 v _selectorToFacetAndPosition[KEY bytes4 s].functionSelectorPosition {
    require selPos[s] == require_uint256(v);
}
hook Sstore _selectorToFacetAndPosition[KEY bytes4 s].functionSelectorPosition uint96 v {
    selPos[s] = require_uint256(v);
}
hook Sload uint256 v _facetFunctionSelectors[KEY address f].functionSelectors.length {
    require fsLen[f] == v;
}
hook Sstore _facetFunctionSelectors[KEY address f].functionSelectors.length uint256 v {
    fsLen[f] = v;
}
hook Sload bytes4 v _facetFunctionSelectors[KEY address f].functionSelectors[INDEX uint256 i] {
    require fsAt[f][i] == v;
}
hook Sstore _facetFunctionSelectors[KEY address f].functionSelectors[INDEX uint256 i] bytes4 v {
    fsAt[f][i] = v;
}
hook Sload uint256 v _facetFunctionSelectors[KEY address f].facetAddressPosition {
    require facetPos[f] == v;
}
hook Sstore _facetFunctionSelectors[KEY address f].facetAddressPosition uint256 v {
    facetPos[f] = v;
}
hook Sload uint256 v currentContract._facetAddresses.length {
    require faLen == v;
}
hook Sstore currentContract._facetAddresses.length uint256 v {
    faLen = v;
}
hook Sload address v _facetAddresses[INDEX uint256 i] {
    require faAt[i] == v;
}
hook Sstore _facetAddresses[INDEX uint256 i] address v {
    faAt[i] = v;
}

/* ---------- INV-21 ---------- */

/// INV-21: every selector that names a facet sits at its stored position in that facet's selector list, and the
/// facet is in `_facetAddresses`. The other three clauses are the converse directions the induction needs: every
/// list entry points back to its selector, every listed facet has selectors and knows its position, and the zero
/// address never has selectors.
invariant selectorTableConsistent()
    (forall bytes4 s. selFacet[s] != 0 =>
        selPos[s] < fsLen[selFacet[s]] && fsAt[selFacet[s]][selPos[s]] == s &&
        facetPos[selFacet[s]] < faLen && faAt[facetPos[selFacet[s]]] == selFacet[s])
    && (forall address f. forall uint256 i. i < fsLen[f] => selFacet[fsAt[f][i]] == f && selPos[fsAt[f][i]] == i)
    && (forall address f. fsLen[f] > 0 => facetPos[f] < faLen && faAt[facetPos[f]] == f)
    && (forall uint256 i. i < faLen => fsLen[faAt[i]] > 0 && facetPos[faAt[i]] == i)
    && fsLen[0] == 0
    filtered { f -> !f.isFallback }

/// Vacuity for INV-21: a cut that registers a selector is reachable
rule selectorTableSatisfy(env e, calldataarg args) {
    requireInvariant selectorTableConsistent();
    uint256 len0 = faLen;
    diamondCut(e, args);
    satisfy faLen > len0;
}

/* ---------- INV-22 and access ---------- */

/// INV-22 (Diamond): the selector table changes only through `diamondCut`, called by the admin
rule selectorTableChangesOnlyByAdminCut(env e, method f, calldataarg args, bytes4 s) filtered {
    f -> !f.isFallback && !f.isView
} {
    address admin0 = admin();
    address facet0 = selFacet[s];
    uint256 len0 = faLen;
    f(e, args);
    assert (selFacet[s] != facet0 || faLen != len0) =>
        f.selector == sig:diamondCut(IDiamondCut.FacetCut[]).selector && e.msg.sender == admin0;
}

rule selectorTableChangesSatisfy(env e, calldataarg args, bytes4 s) {
    address facet0 = selFacet[s];
    diamondCut(e, args);
    satisfy selFacet[s] != facet0;
}

/// Step 5 item 4: only the admin can call `diamondCut`
rule diamondCutOnlyAdmin(env e, calldataarg args) {
    address admin0 = admin();
    diamondCut@withrevert(e, args);
    assert !lastReverted => e.msg.sender == admin0;
}

rule diamondCutSatisfy(env e, calldataarg args) {
    diamondCut@withrevert(e, args);
    satisfy !lastReverted;
}

/// Only the Unitroller's admin can make this Diamond the Unitroller's implementation
rule becomeOnlyUnitrollerAdmin(env e, address unitroller) {
    _become@withrevert(e, unitroller);
    assert !lastReverted => e.msg.sender == unitrollerAdminG[unitroller];
}

rule becomeSatisfy(env e, address unitroller) {
    _become@withrevert(e, unitroller);
    satisfy !lastReverted;
}

/* ---------- fallback ---------- */

/// The facet the fallback looked up for the incoming selector (first lookup only)
persistent ghost bool lookedUp;
persistent ghost address lookedUpFacet;

/// Step 5 item 4: the fallback reverts for a selector with no facet
rule fallbackRevertsWithoutFacet(env e, method f, calldataarg args) filtered { f -> f.isFallback } {
    // Safe: the ghosts start the call clean
    require !lookedUp;
    f@withrevert(e, args);
    assert !lastReverted => lookedUp && lookedUpFacet != 0;
}

rule fallbackSatisfy(env e, method f, calldataarg args) filtered { f -> f.isFallback } {
    require !lookedUp;
    f@withrevert(e, args);
    satisfy !lastReverted;
}
