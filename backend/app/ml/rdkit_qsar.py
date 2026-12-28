"""Optional RDKit molecular descriptors (clearly labelled as QSAR estimates)."""

from app.models.enums import UNKNOWN_VALUE


def compute_rdkit_qsar_descriptors(smiles: str | None) -> dict:
    """Compute molecular descriptors if RDKit is installed and SMILES is provided."""
    if not smiles or not smiles.strip():
        return {"status": UNKNOWN_VALUE, "is_qsar_estimate": True, "descriptors": {}}

    try:
        from rdkit import Chem
        from rdkit.Chem import Crippen, Descriptors, Lipinski, rdMolDescriptors
    except ImportError:
        return {
            "status": UNKNOWN_VALUE,
            "is_qsar_estimate": True,
            "note": "RDKit not installed in environment.",
            "descriptors": {},
        }

    mol = Chem.MolFromSmiles(smiles.strip())
    if mol is None:
        return {"status": UNKNOWN_VALUE, "is_qsar_estimate": True, "descriptors": {}}

    return {
        "status": "ESTIMATE",
        "is_qsar_estimate": True,
        "descriptors": {
            "molecular_weight": round(Descriptors.MolWt(mol), 2),
            "clogp": round(Crippen.MolLogP(mol), 2),
            "tpsa": round(rdMolDescriptors.CalcTPSA(mol), 2),
            "hbd": int(Lipinski.NumHDonors(mol)),
            "hba": int(Lipinski.NumHAcceptors(mol)),
        },
    }
