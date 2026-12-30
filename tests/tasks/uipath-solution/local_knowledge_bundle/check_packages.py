"""Follow each packaged resource to its archive, independently of the CLI."""

import json
from io import BytesIO
from pathlib import Path
from uuid import UUID
from zipfile import ZipFile


def check_package(version, days):
    with ZipFile(f"out/PolicyDocs_{version}.zip") as package:
        definition = "resources/solution_folder/knowledgeBundle/Policy.json"
        resource = json.loads(package.read(definition))["resource"]
        spec = resource["spec"]
        digest = spec["digest"]
        if not digest or resource["resourceVersion"] != digest:
            raise ValueError(f"{version}: inconsistent snapshot version")
        attachment = package.read(f"files/{spec['fileReference']}/{spec['fileName']}")
    with ZipFile(BytesIO(attachment)) as bundle:
        doc = bundle.read("rules.md")
    if doc.decode("utf-8").strip() != f"Returns within {days} days":
        raise ValueError(f"{version}: wrong returns policy")
    UUID(resource["key"])  # Validate the segment but preserve its on-disk spelling.
    return resource["key"], digest, doc


first_key, first_digest, _ = check_package("1.0.0", 14)
key, digest, document = check_package("2.0.0", 30)
if key != first_key or digest == first_digest:
    raise ValueError("The edit must keep the same bundle and change its digest")
source = Path("PolicyDocs/knowledge-bundles") / key / "rules.md"
if source.read_bytes() != document:
    raise ValueError("The editable document differs from the second package")
