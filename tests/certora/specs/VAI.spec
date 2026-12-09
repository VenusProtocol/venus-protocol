/*
 * Step 13 item 6: VAI.sol. Only a ward can mint, and only a ward can add or remove wards. The live ward list is a
 * deployment fact recorded in the report, not proved here.
 */

methods {
    function wards(address) external returns (uint256) envfree;
    function totalSupply() external returns (uint256) envfree;
}

/// Only a ward raises the total supply
rule onlyWardMints(env e, method f, calldataarg args) filtered { f -> !f.isView } {
    bool ward = wards(e.msg.sender) == 1;
    uint256 supply0 = totalSupply();
    f(e, args);
    assert totalSupply() > supply0 => ward;
}

rule mintSatisfy(env e, address usr, uint256 wad) {
    uint256 supply0 = totalSupply();
    mint(e, usr, wad);
    satisfy totalSupply() > supply0;
}

/// Only a ward changes the ward list
rule onlyWardChangesWards(env e, method f, calldataarg args, address guy) filtered { f -> !f.isView } {
    bool ward = wards(e.msg.sender) == 1;
    uint256 w0 = wards(guy);
    f(e, args);
    assert wards(guy) != w0 => ward;
}
