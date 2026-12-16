"""Input checks a new system runs before its first model call.

The evaluated systems each test their components in their own way, and only keyword retrieval
compares the shell version (docs/known-defects.md). Their files are frozen. A system added after
December 2, 2026 calls check_components so that a stale component file stops the run.
"""


def check_components(family, components):
    """Raise ValueError unless every component belongs to the selected family, shell version, and SAP.

    The tests are those of traceability.retrieval.retrieve_components: the family ID, a shell of the
    family, that shell's version, the SAP the shell is linked to, and no component ID given twice.
    """
    shells = {shell["document_id"]: shell for shell in family["shells"]}
    seen = set()
    for component in components:
        component_id, shell = component["component_id"], shells.get(component["shell_id"])
        if (component["family_id"] != family["family_id"] or shell is None or shell["version"] != component["shell_version"]
                or shell["linked_sap_id"] != family["sap"]["document_id"]):
            raise ValueError(f"Component {component_id} does not match the selected SAP and shell version")
        if component_id in seen:
            raise ValueError(f"Duplicate component ID {component_id}")
        seen.add(component_id)
