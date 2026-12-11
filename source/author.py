# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Wave 66 maternal pelvis from the Wave 59 enteric and Wave 65 shunt pipelines."""
from datetime import datetime,timezone
from hashlib import sha256
from math import cos,pi,sin,sqrt,exp
from pathlib import Path
from shutil import copyfile
from struct import unpack_from
from time import sleep
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict, deque, Counter
from itertools import product
import io,json,os,subprocess,re,sys
from pelvic_profiles import BELT, CANAL, N, UTERUS, basin_ring, ligament_endpoints, ligaments, lining_rings, sac_rings, uterine_rings, world
from crossings import surface_pair_screen

HERE = Path(__file__).resolve().parent
SYNTH = Path(r"C:\github\synth\target-prod\debug\synth.exe")
SYNTH_SHA = "8f482ddbda9bf10644d927b88e6f6a25159f6f4ace2f8bcd087a06382a177e04"
JOB = "MATERNAL-BASE"
PRODUCER = "w66-p7-maternal-baseline-pelvis"
NS = "https://schema.qualiadb.org/medical-atlas#"
ASSET_IRI = "urn:qualia:anatomy:medical-atlas:development:maternal:maternal-baseline-gynecoid-pelvic-brim-uterosacral-cardinal-ligaments-and-nonpregnant-to-early-gravid-uterus-skl2:r2"
SLUG = ASSET_IRI.split(":")[-2]
RUN = os.environ.get("MATERNAL_CANDIDATE", "canonical")
WALL = ASSET_IRI + "#maternal-pelvic-and-uterine-tissue"
RIGHTS = "Copyright (c) 2026 Timothy Charles Holborn"
LICENSE = "CC BY-NC-ND 4.0"
LICENSE_IRI = "https://creativecommons.org/licenses/by-nc-nd/4.0/"
HEADER = f"# {RIGHTS}\n# {LICENSE} {LICENSE_IRI}\n"
VAULT_FMA = Path(r"C:\github\ontology\biomedical\FMA\fma.q42")
VAULT_UBERON = Path(r"C:\github\ontology\biomedical\uberon\uberon.q42")
NAMED_CAVITY_FRAGMENTS=("#maternal-true-pelvic-cavity-lumen","#baseline-endometrial-endocervical-lumen")
CAVITIES=[ASSET_IRI + part for part in NAMED_CAVITY_FRAGMENTS]
CERVICAL_CORONAL=-0.011
PLANES=(
    ("axial-obstetric-conjugate",(*N,-.0),0,"Pelvic inlet plane along the obstetric conjugate"),
    ("midsagittal-pelvic-brim-uterus",(1,0,0,0),1,"Midsagittal uterine contour in the registered pelvic frame"),
    ("coronal-cardinal-ligament-sling",(0,0,1,-CERVICAL_CORONAL),1,"Coronal cardinal sling and the separate uterine lumen"),
)
ROSTER=tuple(row[0] for row in PLANES)
EXACT_CONTROLS=(
    ("midsagittal-pelvic-brim-uterus",(1,0,0,0),PLANES[1][0]),
    ("coronal-cardinal-ligament-sling",(0,0,1,-CERVICAL_CORONAL),PLANES[2][0]),
)
SECTION_ANGLES=(29,0,0)
SECTION_REASONS=(
    "The inlet plane contains the native promontory and posterior symphyseal landmarks. It follows the anatomical tilted inlet.",
    "Rule 9b: the exact full-plane control shows the open pelvic basin and uterine contour. The co-framed uterine wall leaf isolates the internal lumen.",
    "Rule 9b: the exact coronal control retains the cardinal slings in situ. The co-framed uterine wall leaf assigns the canal a separate pick.",
)
REFERENCES=(("uterus",17558,"Uterus","0000995","uterus"),)
ADDITIONAL_UBERON=()
SOURCES=(
    ("https://pubmed.ncbi.nlm.nih.gov/27231494/",2016,"Three-dimensional CT pelvimetry in nonpregnant multiparous women. Transverse oval morphology and the separate true, obstetric and diagonal conjugate definitions inform this teaching model."),
    ("https://pmc.ncbi.nlm.nih.gov/articles/PMC3986864/",2012,"MRI-based reconstruction of paired cardinal and deep uterosacral lines of action in asymptomatic adult women. The shape and size of the present tissue strips are schematic."),
    ("https://pubs.rsna.org/doi/10.1148/rg.240184",2025,"Early first-trimester sonographic anatomy and the sequence of visibility of early gestational structures."),
)
REFINEMENT_BOUNDS=(None,[[-.015,-.058,-.034],[.015,-.018,.023]])
FIELD_PADDINGS=(.003,.003)

OVERLAY_INPUTS = (
    ("source.vibe","vibe","authoring/source.vibe"), ("element.n3","n3","semantics/element.n3"),
    ("element.q42","q42","semantics/element.q42"), (f"{SLUG}.q42","q42",f"semantics/{SLUG}.q42"),
    ("element.shacl.ttl","ttl","semantics/element.shacl.ttl"), ("element.shex","shex","semantics/element.shex"),
    ("partonomy-rules.n3","n3","semantics/partonomy-rules.n3"), ("rights/authorship.n3","n3","rights/authorship.n3"),
    ("manifest.q42.yaml","yaml","manifest.q42.yaml"), ("species.md","md","species.md"),
)
def heartbeat():
    folder = HERE / RUN
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"heartbeat.txt").write_text(HEADER+datetime.now(timezone.utc).isoformat()+"\n",encoding="utf-8")

def package_dir():
    return HERE/RUN



def assemble_vibe(name, keys):
    parts = ",".join(f'{{key: "{key}", mesh: {key}}}' for key in keys)
    return f'let {name} = capability.invoke("hypermedia.manifold.sweep_assembly_profile", {{title: "{name}", parts: [{parts}]}});'

def sculpt_vibe(scope=None):
    rows = [HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];']
    uterine=[
        loft_invoke("baseline_envelope",vibe_sections(uterine_rings(UTERUS))),
        loft_invoke("baseline_lumen",vibe_sections(uterine_rings(CANAL,"lumen"))),
        difference_invoke("baseline_uterus","baseline_envelope","baseline_lumen"),
    ]
    if scope==1:
        return "\n".join(rows+uterine)+"\n"
    outer=[basin_ring(station,True) for station in BELT]
    inner=[basin_ring(station) for station in BELT]
    rows.extend((
        loft_invoke("pelvic_outer",vibe_sections(outer),caps=False),
        loft_invoke("pelvic_inner",vibe_sections(inner[::-1]),caps=False),
        loft_invoke("inlet_rim",vibe_sections([outer[-1],inner[-1]]),caps=False,samples=2),
        loft_invoke("outlet_rim",vibe_sections([inner[0],outer[0]]),caps=False,samples=2),
        assemble_vibe("pelvic_shell",("pelvic_outer","pelvic_inner","inlet_rim","outlet_rim")),
        'let basin = capability.invoke("hypermedia.manifold.realize_instances", {instances: {prototype: pelvic_shell.mesh, points: [[0,0,0]]}});',
    ))
    rows.extend(uterine)
    support=ligaments()
    for name,rings in support.items():
        rows.append(loft_invoke(name,vibe_sections(rings)))
    rows.extend((
        assemble_vibe("suspension",tuple(support)),
        assemble_vibe("uterus_and_suspension",("baseline_uterus",*support)),
        assemble_vibe("registered",("basin","baseline_uterus",*support)),
        'let wall_mesh = capability.invoke("hypermedia.manifold.realize_instances", {instances: {prototype: registered.mesh, points: [[0,0,0]]}});',
    ))
    return "\n".join(rows)+"\n"


def seal_invoke(name,lumen_iri):
    index=CAVITIES.index(lumen_iri)
    resolution=56 if index==0 else 48
    surface="wall_mesh" if index==0 else "baseline_uterus"
    padding=f"{FIELD_PADDINGS[index]:.3f}"
    bounds=REFINEMENT_BOUNDS[index]
    refinement="" if bounds is None else f", refinement_bounds: {json.dumps(bounds)}"
    return f"""let {name} = capability.invoke("hypermedia.manifold.seal_sdf_brick_10d", {{
     mesh: {surface}, entity_iri: "{ASSET_IRI}", wall_iri: "{WALL}", lumen_iri: "{lumen_iri}",
     resolution: {resolution}, padding: {padding}, narrow_band_voxels: 4.0{refinement}
}});"""

def compile_mesh(variable, mesh, entity):
    return f'let {variable} = capability.invoke("hypermedia.manifold.compile_10d", {{mesh: {mesh}, entity_iri: "{ASSET_IRI}#{entity}"}});'

def file_bank(rows, entries):
    return "\n".join(rows) + "\nlet mut asset = {files: [\n" + ",\n".join(
        f'{{key: "{key}", resource: {handle}}}' for key,handle in entries.items()
    ) + "\n]};\n"

def preflight(vibe):
    forbidden = r'seal_leaf_assembly_10d|compile_vertebrate_anatomy_10d|import_mesh|fovea_cutter|op\s*:\s*"union"|scale\s*:\s*\[\s*-1'
    if re.search(forbidden,vibe) or re.search(r'anatomy-wave66-[^/"]*\.q42',vibe):
        raise ValueError("Generated Vibe failed native operation and locality preflight")

def overlay_vibe(index=None):
    rows=[sculpt_vibe(index)]
    entries={}
    if index is None:
        rows.extend((
            loft_invoke("lining_envelope",vibe_sections(lining_rings())),
            difference_invoke("endometrial_layer","lining_envelope","baseline_lumen"),
            loft_invoke("early_envelope",vibe_sections(uterine_rings(UTERUS,ga6=True))),
            loft_invoke("early_lumen",vibe_sections(uterine_rings(CANAL,"lumen",ga6=True))),
            difference_invoke("early_uterus_first","early_envelope","early_lumen"),
            loft_invoke("gestational_sac",vibe_sections(sac_rings())),
            difference_invoke("early_uterus","early_uterus_first","gestational_sac"),
            'let exact_sagittal = capability.invoke("hypermedia.manifold.bisect_plane", {mesh: wall_mesh, plane_origin: [0,0,0], plane_normal: [1,0,0], fill_cap: false});',
            f'let exact_coronal = capability.invoke("hypermedia.manifold.bisect_plane", {{mesh: wall_mesh, plane_origin: [0,0,{CERVICAL_CORONAL}], plane_normal: [0,0,1], fill_cap: false}});',
            'let early_dissection = capability.invoke("hypermedia.manifold.bisect_plane", {mesh: early_uterus, plane_origin: [0.004,0,0], plane_normal: [1,0,0], fill_cap: false});',
        ))
        native_products=(
            ("anatomy","wall_mesh"),("pelvic-basin","basin"),("baseline-uterus","baseline_uterus"),
            ("baseline-endometrial-cervical-cast","baseline_lumen"),("baseline-endometrial-layer","endometrial_layer"),
            ("baseline-suspension","uterus_and_suspension.mesh"),("ligament-tissue","suspension.mesh"),
            ("controls/midsagittal-pelvic-brim-uterus","exact_sagittal"),
            ("controls/coronal-cardinal-ligament-sling","exact_coronal"),
            ("stages/ga06-uterine-wall","early_uterus"),
            ("stages/ga06-uterine-dissection","early_dissection"),
            ("stages/ga06-gestational-sac-cast","gestational_sac"),
            *((f"ligaments/{name.replace('_','-')}",name) for name in ligaments()),
        )
        for key,mesh in native_products:
            symbol="compiled_"+key.replace("-","_").replace("/","_")
            rows.append(compile_mesh(symbol,mesh,key.replace("/","-")))
            entries[f"{key}.10d"]=symbol
    else:
        label=NAMED_CAVITY_FRAGMENTS[index][1:]
        rows.append(seal_invoke("sealed",CAVITIES[index]))
        entries.update({f"{label}.10d":"sealed.asset",f"{label}.sdfb":"sealed.field"})
        for key,plane,cavity,_ in PLANES:
            if cavity!=index:
                continue
            symbol="cut_"+key.replace("-","_")
            rows.append(f'let {symbol}=capability.invoke("hypermedia.manifold.configure_interactive_cutaway", {{source: sealed.asset, plane_abcd: [{",".join(map(fmt,plane))}]}});')
            entries[f"sections/{key}.json"]=f"{symbol}.descriptor"
        if index==0:
            joints=[]
            joint_series=("pelvic-reference-root",*NAMED_CAVITY_FRAGMENTS,"uterus","cervical-annulus","sacral-promontory",
                          "posterior-pubic-symphysis",*(name.replace("_","-") for name in ligaments()))
            for i,suffix in enumerate(joint_series):
                iri=ASSET_IRI+(suffix if suffix.startswith("#") else "#"+suffix)
                parent="parent:0," if i else ""
                joints.append(f'{{iri:"{iri}", {parent} swing_twist_rad:[0,0,0,0], solver_regime:0, '
                              'cortical_bmd_mg_cm3:0, trabecular_bv_tv:0, bone_length_m:0.01, segment_mass_kg:0, '
                              'epistemic_tier:6, observation_method:0, confidence_q8:0, flags:0, provenance_assertion_idx:0}')
            rows.append('let rigged=capability.invoke("hypermedia.kinetics.compile_skl2_rig", {source:sealed.asset,joints:['+','.join(joints)+']});')
            entries.update({f"{SLUG}.10d":"rigged.container_10d",f"{SLUG}.sdfb":"sealed.field"})
    vibe=file_bank(rows,entries)
    preflight(vibe)
    return vibe,entries

def run_native_source(folder,vibe):
    write_text(folder/"source.vibe",vibe)
    preflight((folder/"source.vibe").read_text(encoding="utf-8"))
    hmc = folder/"source-leaf.hmc"
    if not hmc.exists():
        native(folder,["produce","--profile","files","--quality-profile","production16",
            "--source",folder/"source.vibe","--out",hmc,"--export-dir",folder/"export"],
            folder/"produce.log")
    return folder/"export"

def probe():
    folder=package_dir()/"geometry"
    export=run_native_source(folder,overlay_vibe()[0])
    for key in ("anatomy","baseline-suspension","baseline-endometrial-cervical-cast","stages/ga06-uterine-dissection"):
        leaf=export/f"{key}.10d"
        preview=folder/f"{key}-preview"
        if not preview.exists():
            native(folder,["preview","--asset",leaf,"--out",preview],preview.with_suffix(".log"))

def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()

def pin(path, expected=None):
    actual = sha(path)
    if expected and actual != expected:
        raise SystemExit(f"digest mismatch {path}\n expected {expected}\n actual   {actual}")
    return {"path": Path(path).as_posix(), "sha256": actual, "bytes": Path(path).stat().st_size}

def write_text(path, text, overwrite=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        prior = path.read_text(encoding="utf-8")
        if prior != text and not overwrite:
            raise SystemExit(f"refusing to overwrite differing {path}")
        if prior == text:
            return pin(path)
    path.write_text(text, encoding="utf-8", newline="\n")
    return pin(path)

def write_json(path, doc, overwrite=False):
    return write_text(path, json.dumps(doc, indent=2, ensure_ascii=False) + "\n", overwrite=overwrite)

def fmt(value):
    text = f"{value:.9f}".rstrip("0").rstrip(".")
    if text == "-0":
        return "0"
    return text

def vibe_sections(rings):
    rows = []
    for ring_pts in rings:
        body = ",".join("[" + ",".join(fmt(axis) for axis in point) + "]" for point in ring_pts)
        rows.append("[" + body + "]")
    return ",\n".join(rows)

def loft_invoke(name, sections, interpolation="cubic", caps=True, samples=2):
    return f"""let {name} = capability.invoke("hypermedia.manifold.loft", {{
    sections: [
{sections}
    ],
    interpolation: "{interpolation}",
    samples: {samples},
    caps: {str(caps).lower()}
}});"""

def difference_invoke(name, a, b):
    return f"""let {name} = capability.invoke("hypermedia.manifold.boolean_3d", {{
    a: {a}, b: {b}, op: "difference"
}});"""

def identity_from_10d(path):
    data = Path(path).read_bytes()
    if data[:6] != b"10d\0\2\0":
        raise SystemExit(f"not a v2 10d: {path}")
    table, count = unpack_from("<II", data, 56)
    sections = {}
    for j in range(count):
        row = table + 24 * j
        kind = data[row]
        offset, size = unpack_from("<II", data, row + 4)
        sections[kind] = data[offset : offset + size]
    mid = sections.get(15, b"")
    fields = {}
    for j in range(112, len(mid), 48):
        kind = unpack_from("<H", mid, j + 8)[0]
        section = unpack_from("<I", mid, j + 20)[0]
        offset, size = unpack_from("<QQ", mid, j + 28)
        fields.setdefault(kind, []).append(sections.get(section, b"")[offset : offset + size])
    holo = fields.get(0x306, [b""])[0]
    sdfb = fields.get(0x307, [b""])[0]
    cbld = fields.get(0x305, [b""])[0]
    mesh = sections.get(1, b"")
    mesh_vertices = unpack_from("<I", mesh, 4)[0] if len(mesh) >= 12 else 0
    mesh_triangles = unpack_from("<I", mesh, 8)[0] if len(mesh) >= 12 else 0
    blob = data
    return {
        "sha256": sha256(data).hexdigest(),
        "archetype_entity_id": mid[16:32].hex() if len(mid) >= 32 else None,
        "bytes": len(data),
        "typed": {f"0x{kind:03x}": len(payloads) for kind, payloads in sorted(fields.items())},
        "section_types": {f"0x{kind:02x}": len(payload) for kind, payload in sorted(sections.items())},
        "has_sdfb": 0x307 in fields or 24 in sections,
        "has_holo": 0x306 in fields and holo[:4] == b"HOLO",
        "has_cbld": 0x305 in fields,
        "has_aref": 0x301 in fields,
        "has_iovr": 0x302 in fields,
        "has_inst": 0x303 in fields,
        "has_skl2": 0x10 in sections,
        "holo_magic": holo[:4].decode("ascii", errors="replace") if holo else None,
        "sdfb_magic": sdfb[:4].decode("ascii", errors="replace") if sdfb else (
            sections.get(24, b"")[:4].decode("ascii", errors="replace") if 24 in sections else None
        ),
        "cbld_magic": cbld[:4].decode("ascii", errors="replace") if cbld else None,
        "inline_mesh": 1 in sections,
        "mesh_vertex_count": mesh_vertices,
        "mesh_triangle_count": mesh_triangles,
    }

def gpu_busy(text):
    lowered = (text or "").lower()
    return any(
        token in lowered
        for token in (
            "gpu busy",
            "gpu is busy",
            "device busy",
            "resource busy",
            "slot busy",
            "in use by another",
            "vk_error_device_lost",
            "vk_not_ready",
            "failed to create device",
            "queue is busy",
        )
    )

def native(cwd, args, log=None, timeout=3600, check=True, gpu=False):
    heartbeat()
    if sha(SYNTH) != SYNTH_SHA:
        raise SystemExit("synth.exe digest is not 0.0.41.21")
    env = os.environ.copy()
    env["SYNTH_INPUT_ROOT"] = r"C:\github"
    env["SYNTH_OUTPUT_ROOT"] = str(HERE)
    command = [str(SYNTH), *map(str, args)]
    delays = (0, 120, 180) if gpu else (0,)
    last = None
    for attempt, delay in enumerate(delays):
        heartbeat()
        if delay:
            sleep(delay)
        if log is None:
            result = subprocess.run(
                command, cwd=cwd, env=env, timeout=timeout, capture_output=True, encoding="utf-8"
            )
            text = (result.stdout or "") + "\n" + (result.stderr or "")
        else:
            log.parent.mkdir(parents=True, exist_ok=True)
            mode = "wb" if attempt == 0 else "ab"
            with log.open(mode) as handle:
                if attempt:
                    handle.write(f"\n--- GPU retry after {delay}s ---\n".encode("utf-8"))
                result = subprocess.run(
                    command, cwd=cwd, env=env, timeout=timeout, stdout=handle, stderr=subprocess.STDOUT
                )
            text = log.read_text(encoding="utf-8", errors="replace") if result.returncode else ""
        last = result
        if result.returncode == 0:
            return result
        if not gpu or not gpu_busy(text) or attempt == len(delays) - 1:
            if check:
                raise subprocess.CalledProcessError(result.returncode, command, output=text)
            return result
    return last

def vault_po(vault, iri):
    query = f"SELECT ?p ?o WHERE {{ <{iri}> ?p ?o }}"
    raw = native(HERE, ["sparql", "--vault", vault, "--query", query, "--format", "json", "--limit", "24"])
    facts = json.loads(raw.stdout)
    bindings = facts.get("bindings", [])
    labels = []
    for row in bindings:
        pred = str(row.get("?p", ""))
        obj = str(row.get("?o", "")).removesuffix("@en")
        if (
            pred.endswith("#label")
            or pred.endswith("/label")
            or pred.endswith("preferred_name")
            or pred.endswith("synonym")
            or pred.endswith("hasExactSynonym")
        ):
            labels.append(obj)
    return {
        "vault": pin(vault),
        "iri": iri,
        "predicateObjectKeys": ["?p", "?o"],
        "returned": facts.get("returned", len(bindings)),
        "labels": labels,
        "sample": bindings[:6],
    }

def read_label(vault, iri, label):
    query = ("SELECT ?p ?label WHERE { "
             f"<{iri}> ?p ?label }}")
    result = native(HERE,["sparql","--vault",vault,"--query",query,"--format","json","--limit",180])
    bindings = json.loads(result.stdout).get("bindings",[])
    labels = [str(row["?label"]).removesuffix("@en") for row in bindings
              if str(row.get("?p","")).endswith(("#label","preferred_name","hasExactSynonym"))]
    if label.casefold() not in {x.casefold() for x in labels}:
        raise ValueError(f"Missing {label} at {iri}: {labels}")
    return {"vault":pin(vault),"iri":iri,"requiredLabel":label,"returnedLabels":labels}

def confirm_identity():
    refs = [read_label(vault,iri,label) for key,fma,fl,uberon,ul in REFERENCES
            for vault,iri,label in (
                (VAULT_FMA,f"http://purl.org/sig/ont/fma/fma{fma}",fl),
                (VAULT_UBERON,f"http://purl.obolibrary.org/obo/UBERON_{uberon}",ul),
            )]
    return refs + [read_label(VAULT_UBERON,f"http://purl.obolibrary.org/obo/UBERON_{code}",label) for _,code,label in ADDITIONAL_UBERON]

def rdf_header():
    return HEADER + f"""@prefix a: <{NS}> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix fma: <http://purl.org/sig/ont/fma/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
"""

# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/

def overlay_n3():
    def iri(name):
        return f"<{ASSET_IRI}#{name}>"
    rows=[
        rdf_header(),
        f'<{ASSET_IRI}> a a:MaternalPelvicReference ; a:atlasJob "{JOB}" ; '
        f'a:wallSurface <{WALL}> ; a:lumenCavity <{CAVITIES[0]}>, <{CAVITIES[1]}> ; '
        f'a:hasStage {iri("baseline")}, {iri("early-gravid")}; '
        f'a:stageScope "Nonpregnant reference and schematic obstetric GA6 comparison" ; '
        f'dct:rights "{RIGHTS}" ; dct:license <{LICENSE_IRI}> .',
        f'{iri("pelvic-reference-root")} a a:AnatomicalFrame ; a:axes "Left, superior, anterior; metre" .',
        f'{iri("baseline")} a a:NonpregnantReference ; a:hasStructure {iri("uterus")} ; '
        'a:memberKey "outputs/baseline-uterus.10d" .',
        f'{iri("early-gravid")} a a:EarlyGravidReference ; a:obstetricGestationalWeek 6 ; '
        f'a:hasStructure {iri("gestational-sac")} ; a:memberKey "outputs/stages/ga06-uterine-wall.10d" .',
        f'{iri("gestational-sac")} a a:EarlyGestationalSac ; a:partOf {iri("early-gravid")} ; '
        'a:memberKey "outputs/stages/ga06-gestational-sac-cast.10d" .',
        f'<{CAVITIES[0]}> a a:OpenPelvicBasin ; a:partOf <{ASSET_IRI}> ; '
        'a:cranialBoundary "Anatomical brim opening" ; a:caudalBoundary "Pelvic floor outlet crop" .',
        f'<{CAVITIES[1]}> a a:EndometrialEndocervicalConduit ; '
        f'fma:contained_in {iri("uterus")} ; a:partOf <{ASSET_IRI}> ; '
        f'a:memberKey "outputs/{NAMED_CAVITY_FRAGMENTS[1][1:]}.10d" .',
        f'{iri("uterus")} a a:AnteflexedUterus ; fma:contained_in <{CAVITIES[0]}> ; '
        f'a:parentCavityId <{CAVITIES[0]}> ; a:suspendedById {iri("cervical-support-sling")} ; '
        f'a:hasLayer {iri("myometrium")}, {iri("endometrium")} ; '
        f'a:hasStructure {iri("cervix")} .',
        f'{iri("endometrium")} a a:EndometrialLining ; a:partOf {iri("uterus")} ; '
        'a:memberKey "outputs/baseline-endometrial-layer.10d" .',
        f'{iri("myometrium")} a a:MyometrialEnvelope ; a:partOf {iri("uterus")} .',
        f'{iri("cervix")} a a:UterineCervix ; a:partOf {iri("uterus")} ; '
        f'a:hasStructure {iri("internal-os")}, {iri("external-os")} .',
        f'{iri("pelvic-floor")} a a:PelvicFloorInterface ; a:partOf <{WALL}> .',
        f'{iri("cervical-support-sling")} a a:ApicalSuspension ; a:partOf <{WALL}> .',
        f'{iri("pelvic-brim")} a a:GynecoidInletBoundary ; a:partOf <{WALL}> ; '
        f'a:hasStructure {iri("sacral-promontory")}, {iri("pectineal-line-left")}, {iri("pectineal-line-right")}, {iri("posterior-pubic-symphysis")} .',
        f'{iri("obstetric-conjugate")} a a:ModelledInletDiameter ; a:fromLandmark {iri("sacral-promontory")} ; '
        f'a:toLandmark {iri("posterior-pubic-symphysis")} ; a:plannedDistanceM "0.116" ; '
        'a:distanceScope "Modeled posterior-superior symphyseal station in the measured inlet plane" .',
    ]
    for name,fma,_,uberon,_ in REFERENCES:
        rows.append(f'{iri(name)} a:fmaClass <http://purl.org/sig/ont/fma/fma{fma}> ; a:uberonClass <http://purl.obolibrary.org/obo/UBERON_{uberon}> .')
    for name in ligaments():
        side,kind=name.split("_")
        key=f"{side}-{kind}"
        origin=f"{side}-pelvic-sidewall" if kind=="cardinal" else f"{side}-posterolateral-sacral-fascia"
        insertion=f"{side}-lateral-cervix" if kind=="cardinal" else f"{side}-posterolateral-cervix"
        rows.append(f'{iri(key)} a a:SuspensoryLigament ; a:partOf {iri("cervical-support-sling")} ; '
                    f'a:fromLandmark {iri(origin)} ; a:toLandmark {iri(insertion)} ; a:laterality "{side}" ; '
                    f'a:memberKey "outputs/ligaments/{key}.10d" .')
    for name,plane,index,label in PLANES:
        rows.append(f'{iri("section-"+name)} a a:NamedSection ; a:partOf <{ASSET_IRI}> ; a:sectionKey "{name}" ; '
                    f'a:rosterSection "{name}" ; a:displayLabel "{label}" ; a:plane "{",".join(map(fmt,plane))}" ; '
                    f'a:offsetM "{fmt(plane[3])}" ; a:planeAngleDegrees {SECTION_ANGLES[index]} ; '
                    f'a:planeReason "{SECTION_REASONS[index]}" ; a:sectionLumen <{CAVITIES[index]}> ; '
                    f'a:memberKey "outputs/sections/{name}.json" .')
    for name,plane,companion in EXACT_CONTROLS:
        rows.append(f'{iri("control-"+name)} a a:MorphologyControl ; a:partOf <{ASSET_IRI}> ; '
                    f'a:controlPlane "{",".join(map(fmt,plane))}" ; a:companionSection {iri("section-"+companion)} ; '
                    f'a:memberKey "outputs/controls/{name}.10d" .')
    for url,year,description in SOURCES:
        rows.append(f'<{ASSET_IRI}> dct:source <{url}> . <{url}> dct:date "{year}" ; dct:description "{description}" .')
    return "\n".join(rows)+"\n"


def overlay_shacl():
    return rdf_header()+'''@prefix sh: <http://www.w3.org/ns/shacl#> .
a:MaternalPelvicReferenceShape a sh:NodeShape ; sh:targetClass a:MaternalPelvicReference ;
    sh:property a:TwoCavityProperty, a:TwoStageProperty .
a:TwoCavityProperty a sh:PropertyShape ; sh:path a:lumenCavity ; sh:minCount 2 ; sh:maxCount 2 ; sh:nodeKind sh:IRI .
a:TwoStageProperty a sh:PropertyShape ; sh:path a:hasStage ; sh:minCount 2 ; sh:maxCount 2 ; sh:nodeKind sh:IRI .
a:NamedSectionShape a sh:NodeShape ; sh:targetClass a:NamedSection ; sh:property a:SelectedLumenProperty .
a:SelectedLumenProperty a sh:PropertyShape ; sh:path a:sectionLumen ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:IRI .
a:AttachmentShape a sh:NodeShape ; sh:targetClass a:SuspensoryLigament ; sh:property a:FromProperty, a:ToProperty .
a:FromProperty a sh:PropertyShape ; sh:path a:fromLandmark ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:IRI .
a:ToProperty a sh:PropertyShape ; sh:path a:toLandmark ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:IRI .
'''


def overlay_shex():
    return HEADER+f'''PREFIX a: <{NS}>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
<MaternalReference> {{ a:hasStage IRI {{2}} ; a:lumenCavity IRI {{2}} }}
<Ligament> {{ a:fromLandmark IRI ; a:toLandmark IRI ; a:laterality xsd:string }}
<Section> {{ a:sectionKey xsd:string ; a:sectionLumen IRI }}
'''


def overlay_rules():
    return rdf_header()+'''{ ?part a:partOf ?parent . ?parent a:partOf ?ancestor . }
=> { ?part a:partOf ?ancestor . } .
{ ?part fma:contained_in ?parent . ?parent fma:contained_in ?ancestor . }
=> { ?part fma:contained_in ?ancestor . } .
'''


def overlay_authorship():
    return rdf_header()+f'<{ASSET_IRI}> dct:creator "Timothy Charles Holborn" ; dct:rights "{RIGHTS}" ; dct:license <{LICENSE_IRI}> .\n'


def overlay_manifest():
    sections=[]
    for name,plane,index,label in PLANES:
        angle=SECTION_ANGLES[index]
        reason=SECTION_REASONS[index]
        sections.extend((f"  - key: {name}",f"    rosterSection: {name}",f"    displayLabel: {label}",
                         f"    plane: [{','.join(map(fmt,plane))}]",f"    angleDegrees: {angle}",
                         f"    offsetM: {fmt(plane[3])}",f"    reason: {json.dumps(reason)}",
                         f'    cavity: "{CAVITIES[index]}"'))
    controls="\n".join(f"  - key: {name}\n    plane: [{','.join(map(fmt,plane))}]\n    companion: {companion}"
                         for name,plane,companion in EXACT_CONTROLS)
    return HEADER+f"""schema: yaml-ld-q42/v2
assetId: "{ASSET_IRI}"
asset_id: "{ASSET_IRI}"
jobId: {JOB}
type: MaternalPelvicReference
status: engineering-candidate
qualityProfile: production16
frame:
  unit: metre
  axes: [left, superior, anterior]
references:
  baseline: Nonpregnant anteflexed reference
  earlyGravid: Nominal GA6 stage comparison
  gestationalAgeBasis: Obstetric gestational weeks
asset:
  geometry: {SLUG}.10d
  field: {SLUG}.sdfb
  semantics: semantics/element.q42
hmc:
  geometry: outputs/{SLUG}.10d
  field: outputs/{SLUG}.sdfb
  semanticVault: outputs/semantics/{SLUG}.q42
sections:
{chr(10).join(sections)}
nativeMorphologyControls:
{controls}
strata:
  L0: Native signed interfaces and open pelvic basin contour
  L1: Static SKL2 brim and ligament anchors
  L2: Tissue deformation outside the geometric reference
  L3: Molecular kinetics outside the geometric reference
  L4: Endometrial lining and early uterine stage comparison
  L5: Registered pelvic and visceral teaching frame
  L6: L6QuantumPhysics
  L6QuantumPhysics: Outside geometric scope
rights:
  copyright: {RIGHTS}
  license: {LICENSE}
  licenseIri: {LICENSE_IRI}
"""


def overlay_species():
    sources="\n".join(f"- {year}. {description} <{url}>" for url,year,description in SOURCES)
    return HEADER+f"""
# Human maternal baseline and early-gravid pelvic reference

The model depicts an original, schematic transverse-oval gynecoid
pelvic brim. The tilted inlet frame follows a modeled distance of
116 mm between the sacral promontory region and posterior superior
symphyseal surface. This obstetric reference differs from the diagonal
conjugate measured to the lower symphysis and the anatomical conjugate
measured to its superior border. The inlet is a teaching example rather
than a population standard. The published CT cohort comprised
nonpregnant multiparous women.

The regional pelvic wall includes stylized iliac, ischial, pubic,
sacral and floor relief. The superior inlet and inferior floor outlet
remain open. Organ occupancy, pelvic neurovascular detail and
individual pelvic floor apertures are outside this district.
The baseline uterus shows anteflexion, fundal shoulders, a tapered
body, an isthmic neck and a continuous endocervical canal. A registered
endometrial lining leaf records the tissue layer separately. The
baseline potential lumen is slightly expanded for legible picks.
Sealed cervical terminal faces represent finite sampling cuts.

Paired cardinal strips run from the lateral wall to the lateral
cervix. Their line of action slopes into the cervical attachment.
Paired uterosacral strips run caudally from the posterolateral sacral
region to the posterior cervix. Finite terminal surfaces sit at
close-clearance reference attachments. Their widths, depth, texture
and mechanical behavior are schematic. SKL2 carries static labels
for the pelvic reference, two lumina, cervical regions and four
suspensory anchors. Bladder, rectum and vaginal fornices are omitted.

The nominal obstetric GA6 overlay preserves the same pelvic frame
and shows a modestly expanded uterus and a fundal endometrial-region
sac. Sizes depict a teaching comparison. The stages represent
separate illustrations without a donor trajectory, clinical diagnosis
or dynamic ligament loading.

## Evidence

{sources}
"""


def sparql_read(folder,vault,query):
    native_result = native(folder,["sparql","--vault",vault,"--query",query,"--format","json","--limit",1000])
    result = json.loads(native_result.stdout)
    return result.get("bindings",[])

def prepare_overlay(ontology):
    folder = package_dir()
    docs = {
        "source.vibe":overlay_vibe()[0],
        "element.n3":overlay_n3(),"element.shacl.ttl":overlay_shacl(),"element.shex":overlay_shex(),
        "partonomy-rules.n3":overlay_rules(),"authorship.n3":overlay_authorship(),
        "rights/authorship.n3":overlay_authorship(),"manifest.q42.yaml":overlay_manifest(),
        "species.md":overlay_species(),
    }
    for name,doc in docs.items():
        write_text(folder/name,doc)
    prior=[
        HERE.parent.parent/"anatomy-wave60/musc-pelvic-floor-r2/author.py",
        HERE.parent.parent/"anatomy-wave62/maternal-gravid-uterus-r2/author.py",
        HERE.parent.parent/"anatomy-wave63/pelvis-si-pubic-tethers-r3/author.py",
    ]
    write_json(folder/"source-register.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "synth":pin(SYNTH),"ontologyReadback":ontology,
        "evidence":[{"url":url,"year":year} for url,year,_ in SOURCES],
        "priorAuthoringReferences":[pin(path) for path in prior],
        "priorGeometryScope":"Previous pelvic floor, gravid layer and pelvic ring production guides inform new regional native lofts.",

    })
    p,f,l = f"<{NS}sectionKey>",f"<{NS}sectionLumen>",f"<{NS}plane>"
    query = f"SELECT ?section ?name ?lumen ?plane WHERE {{ ?section {p} ?name . ?section {f} ?lumen . ?section {l} ?plane . }}"
    window_query = f"SELECT ?week WHERE {{ <{ASSET_IRI}#early-gravid> <{NS}obstetricGestationalWeek> ?week . }}"
    vaults = []
    triple_query = "SELECT ?s ?p ?o WHERE { ?s ?p ?o }"
    for base in ("element",SLUG):
        vault = folder/f"{base}.q42"
        if not vault.exists():
            native(folder,["compile","--source",folder/"element.n3","--out",vault,"--format","n3"],
                   folder/f"{base}-compile.log")
        sections = sparql_read(folder,vault,query)
        window = sparql_read(folder,vault,window_query)
        assert len(window)==1 and str(window[0]["?week"]).split("^^",1)[0].strip('"')=="6", window
        assert sorted((row["?name"],row["?lumen"].strip("<>")) for row in sections) == sorted(
            (name,CAVITIES[cavity]) for name,_,cavity,_ in PLANES), sections
        vaults.append({"vault":pin(vault),"sections":sections,"stageBindings":window,
                       "tripleReadback":sparql_read(folder,vault,triple_query)})
    graphs = [sorted(json.dumps(row,sort_keys=True) for row in v["tripleReadback"]) for v in vaults]
    assert graphs[0] == graphs[1], (len(graphs[0]),len(graphs[1]))
    write_json(folder/"semantic-parity.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "parity":True,"tripleCount":len(graphs[0]),"byteEqual":sha(folder/"element.q42")==sha(folder/f"{SLUG}.q42"),
        "namedSectionQuery":query,"stageQuery":window_query,"graphs":vaults,
    })

def phase_folder(index):
    return package_dir()/"section-sources"/("pelvic","uterine")[index]


def split_pass(index):
    folder = phase_folder(index)
    vibe,entries = overlay_vibe(index)
    export = run_native_source(folder,vibe)
    return [(f"retained/{key}",Path(key).suffix[1:],key,export/key) for key in entries]

def geometry_pass():
    folder = package_dir()/"geometry"
    vibe,entries = overlay_vibe()
    export = run_native_source(folder,vibe)
    return [(f"retained/geometry/{key}","10d",key,export/key) for key in entries if key!="anatomy.10d"]


def produce_overlay():
    folder = package_dir()
    hmc = folder/f"{SLUG}.hmc"
    export = folder/"export"
    leaf,field = export/f"{SLUG}.10d",export/f"{SLUG}.sdfb"
    if hmc.is_file():
        return identity_from_10d(leaf),leaf,field,hmc
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(split_pass,i) for i in range(2)]
        jobs.append(pool.submit(geometry_pass))
        retained = [row for job in jobs for row in job.result()]
    bindings = [(filename,kind,key,folder/filename) for filename,kind,key in OVERLAY_INPUTS]
    bindings += retained
    for i,fragment in enumerate(NAMED_CAVITY_FRAGMENTS):
        source = phase_folder(i)/"source.vibe"
        bindings.append((f"section-source-{i}.vibe","vibe",f"authoring/section-source-{i}.vibe",source))
    rows = [f'{{key: "{key}", kind: "{kind}", input: "{input_key}"}}' for input_key,kind,key,_ in bindings]
    pack = folder/"repack.vibe"
    write_text(pack,HEADER.replace("# ","// ")+"let mut asset = {files: [\n"+",\n".join(rows)+"\n]};\n")
    preflight(pack.read_text(encoding="utf-8"))
    args = ["produce","--profile","files","--quality-profile","production16",
            "--source",pack,"--out",hmc,"--export-dir",export,"--present",folder/f"{SLUG}.html"]
    for key, kind, source in dict.fromkeys((key,kind,source) for key,kind,_,source in bindings):
        args += ["--input",key,kind,source]
    native(folder,args,folder/"repack.log")
    return identity_from_10d(leaf),leaf,field,hmc



def read_cbor(stream):
    # QBDL v1 writes a definite-length CBOR footer.
    def take(count):
        data = stream.read(count)
        if len(data) != count:
            raise ValueError("Truncated CBOR footer")
        return data

    header = take(1)[0]
    kind, extra = divmod(header, 32)
    if extra >= 28:
        raise ValueError("Unsupported CBOR header")
    value = extra if extra < 24 else int.from_bytes(take(1 << (extra - 24)), "big")
    if kind == 0:
        return value
    if kind == 1:
        return -1 - value
    if kind == 2:
        return take(value)
    if kind == 3:
        return take(value).decode("utf-8")
    if kind == 4:
        return [read_cbor(stream) for _ in range(value)]
    if kind == 5:
        return {read_cbor(stream): read_cbor(stream) for _ in range(value)}
    if kind == 7 and extra in (20, 21, 22):
        return {20: False, 21: True, 22: None}[extra]
    raise ValueError("Unsupported CBOR type in package index")

def verify_hmc_members(bundle, export, names):
    """Verify native bundle contents against their indexed and exported bytes."""
    verified = {}
    with bundle.open("rb") as stream:
        header = stream.read(64)
        version, flags, count, start, size, total = unpack_from("<HHIQQQ", header, 4)
        if header[:4] != b"QBDL" or version != 1 or total != bundle.stat().st_size or start+size != total:
            raise RuntimeError(f"Invalid QBDL bundle structure: {bundle}")
        stream.seek(start)
        index = io.BytesIO(stream.read(size))
        rows = read_cbor(index)
        entries = {row["key"]:row for row in rows}
        if count != len(entries) or index.tell() != size:
            raise RuntimeError(f"Invalid QBDL member index: {bundle}")
        for name in names:
            key = "outputs/" + name
            row = entries[key]
            offset,length = row["offset"],row["length"]
            if offset < 64 or offset%(4096 if flags & 1 else 64) or offset+length > start:
                raise RuntimeError(f"Invalid QBDL member extent: {key}")
            stream.seek(offset)
            data = stream.read(length)
            digest = sha256(data).hexdigest()
            if digest != bytes(row["sha256"]).hex() or digest != sha(export/name):
                raise RuntimeError(f"QBDL member digest mismatch: {key}")
            verified[key] = digest
    return verified


def mesh_sections(path):
    """Read canonical quantized vertices and the native index buffer."""
    data = path.read_bytes()
    table, count = unpack_from("<II",data,56)
    start, length = next(
        unpack_from("<II", data, table+24*i+4) for i in range(count)
        if data[table+24*i] == 1
    )
    mesh = data[start:start+length]
    flags, verts, tris = unpack_from("<H2xII",mesh,0)
    positions = [unpack_from("<3H",mesh,40+6*i) for i in range(verts)]
    face_format = "<3H" if flags & 1 else "<3I"
    width = 6 if flags & 1 else 12
    faces = [unpack_from(face_format,mesh,40+6*verts+width*j) for j in range(tris)]
    mins = unpack_from("<3f",mesh,12)
    maxs = unpack_from("<3f",mesh,24)
    return positions, faces, mins, maxs

def reopen_overlay():
    heartbeat()
    folder = package_dir()
    hmc = folder / f"{SLUG}.hmc"
    strict = folder / "strict" / f"{SLUG}.hmc"
    export = folder / "strict" / "export"
    present = folder / "strict" / f"{SLUG}.html"
    strict.parent.mkdir(exist_ok=True)
    if not strict.exists():
        if export.exists() or present.exists():
            raise SystemExit(f"create-only refuse {strict} or {export} or {present}")
        native(
            folder,
            ["produce", "--reopen", hmc, "--out", strict, "--export-dir", export, "--present", present],
            folder / f"{RUN}-reopen.log",
            timeout=1800,
            gpu=True,
        )
    return sha(hmc) == sha(strict), strict

def preview_overlay():
    heartbeat()
    folder = package_dir()
    out = folder / "preview"
    leaf = folder / "export" / f"{SLUG}.10d"
    if out.exists():
        return out
    native(
        folder,
        [
            "preview",
            "--asset",
            leaf,
            "--out",
            out,
            "--hmc",
            folder / f"{SLUG}.hmc",
            "--asset-key",
            f"outputs/{SLUG}.10d",
        ],
        folder / f"{RUN}-preview.log",
        timeout=900,
        gpu=True,
    )
    return out

def inlet_shot(folder,leaf,hmc=None):
    """Native superior review in the shared anatomical frame."""
    parent=folder/"supplement-preview"
    out=parent/"superior-inlet"
    if out.exists():
        return out
    params={
        "side":1024,"camera_yaw":.08,"camera_pitch":1.38,"camera_distance":.42,
        "camera_target":[0,-.021,-.011],"sun_direction":[.42,.72,-.25],
        "direct_intensity":1.0,"ambient_intensity":.49,"clear_color":[.87,.88,.90,1],
        "shadows":True,"ao_enabled":True,"ao_radius":.065,"ao_strength":.61,
        "clip_id":None,"times":[0.0],
    }
    write_json(parent/"superior-inlet-shot-recipe.json",{"copyright":RIGHTS,"license":LICENSE,
               "licenseIri":LICENSE_IRI,"reviewScope":"Superior pelvic inlet and in-situ uterine suspension",
               "nativeParameters":params})
    spec=parent/"superior-inlet.shot"
    write_text(spec,json.dumps(params))
    args=["preview","--asset",leaf,"--out",out,"--shot",spec]
    if hmc:
        args+=["--hmc",hmc,"--asset-key",f"outputs/{SLUG}.10d"]
    native(folder,args,parent/"superior-inlet-shot.log",gpu=True)
    return out


def verify_overlay():
    folder = package_dir()
    log = folder / f"{RUN}-verify.log"
    native(folder, ["verify-outputs", folder / "export"], log, timeout=180)
    result=json.loads(log.read_text(encoding="utf-8"))
    assert result.get("overall_technical_status")=="pass", result
    return log

def validate_overlay(leaf):
    run=package_dir()
    model_inputs = {
        "height_or_length_m": (sum(abs(v) for v in [mesh_sections(leaf)[2][1],mesh_sections(leaf)[3][1]]), "Derived"),
        "body_mass_kg": ("No body mass claim", "ModelAssumption"),
        "cortical_bmd_g_cm3": ("Cortical mineral density is outside the model", "ModelAssumption"),
        "kinematic_solver_regime": ("SKL2 static maternal pelvic suspension registration", "ModelAssumption"),
        "joint_swing_twist_limits": ([0,0,0,0], "ModelAssumption"),
        "musculotendon_actuation_pathways": ("Unmeasured excitation and contraction timing", "ModelAssumption"),
        "multiscale_strata_l0_l6": (["L0","L1","L2","L3","L4","L5","L6QuantumPhysics"], "Derived"),
    }
    payload = {
        "subject_class":"HumanAnatomy",
        "asset_10d_path":str(run/"export"/f"{SLUG}.10d"),
        "fields":[{"name":name,"value":value,"claim_basis":basis}
                  for name,(value,basis) in model_inputs.items()],
        "data_ttl":(run/"element.n3").read_text(encoding="utf-8"),
        "shapes_ttl":(run/"element.shacl.ttl").read_text(encoding="utf-8"),
    }
    write_json(run/"parameter-ledger.json",{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,"subjectClass":"HumanAnatomy","fields":payload["fields"],"measuredGeometry":identity_from_10d(leaf),"unknowns":["Patient-specific maternal mass", "Ligament elasticity", "Pregnancy-related mechanical loading"]})
    requests = [
        {"jsonrpc":"2.0","id":1,"method":"initialize","params":{
            "protocolVersion":"2025-03-26","capabilities":{},
            "clientInfo":{"name":"wave66-maternal-baseline-author","version":"1"}}},
        {"jsonrpc":"2.0","method":"notifications/initialized"},
        {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{
            "name":"synth_validate_model","arguments":payload}},
    ]
    if sha(SYNTH) != SYNTH_SHA:
        raise RuntimeError("Pinned Synth executable digest changed")
    env = dict(os.environ, SYNTH_INPUT_ROOT=r"C:\github", SYNTH_OUTPUT_ROOT=str(HERE))
    result = subprocess.run([str(SYNTH),"mcp"],cwd=HERE,env=env,
                            input="\n".join(map(json.dumps,requests))+"\n",
                            capture_output=True,encoding="utf-8",timeout=180)
    (run/"validate.log").write_text(result.stdout+"\n"+result.stderr,encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"Pinned Synth validation failed, see {run/'validate.log'}")
    messages = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    response = next(message for message in messages if message.get("id") == 2)
    if response.get("error") or response["result"].get("isError"):
        raise RuntimeError(f"Pinned Synth model validation error: {response}")
    content = response["result"].get("structuredContent")
    if content is None:
        content = json.loads(response["result"]["content"][0]["text"])
    if content.get("status") != "pass":
        raise RuntimeError(f"Pinned Synth model validation did not pass, see {run/'validate.log'}")
    return content

def cut_contours(surface, plane, retain_points=False):
    """Measure closed cavity contours in the native triangle surface."""
    pivot = max(range(3), key=lambda axis: abs(plane[axis]))
    axes = [axis for axis in range(3) if axis != pivot]
    graph = defaultdict(set)
    for triangle in surface:
        values = [sum(p[i]*plane[i] for i in range(3)) + plane[3] for p in triangle]
        hits = set()
        for i in range(3):
            j = (i + 1) % 3
            if (values[i] < 0) == (values[j] < 0):
                continue
            t = values[i] / (values[i] - values[j])
            hits.add(tuple(round((triangle[i][axis] + t*(triangle[j][axis] - triangle[i][axis])) * 1e8)
                           for axis in axes))
        if len(hits) == 2:
            first, second = hits
            graph[first].add(second)
            graph[second].add(first)
    remaining = set(graph)
    loops = []
    open_vertices = sum(len(neighbors) != 2 for neighbors in graph.values())
    while remaining:
        first = min(remaining)
        stack, component = [first], {first}
        while stack:
            point = stack.pop()
            unseen = graph[point] - component
            component.update(unseen)
            stack.extend(unseen)
        remaining.difference_update(component)
        if len(component) < 3 or any(len(graph[point]) != 2 for point in component):
            continue
        points, visited = [first], {first}
        previous, point = first, min(graph[first])
        while point not in visited:
            points.append(point)
            visited.add(point)
            following, = graph[point] - {previous}
            previous, point = point, following
        if point != first or visited != component:
            raise ValueError("Closed mesh section failed to trace a simple polygon")
        pairs = list(zip(points, points[1:] + points[:1]))
        moments = [(a[0]*b[1]-a[1]*b[0], a, b) for a, b in pairs]
        twice_area = sum(c for c, _, _ in moments)
        if abs(twice_area) < 1:
            continue
        xyz = [0.0, 0.0, 0.0]
        for k, axis in enumerate(axes):
            xyz[axis] = sum(c*(a[k]+b[k]) for c, a, b in moments) * 1e-8 / (3*twice_area)
        xyz[pivot] = -(plane[3] + sum(plane[axis]*xyz[axis] for axis in axes)) / plane[pivot]
        area = abs(twice_area) * 0.5 * 1e-10 / abs(plane[pivot])
        info={"centroidM":xyz,"areaMm2":area}
        if retain_points:
            polygon=[]
            for sample in points:
                vertex=[0.,0.,0.]
                for k,axis in enumerate(axes):
                    vertex[axis]=sample[k]*1e-8
                vertex[pivot]=-(plane[3]+sum(plane[axis]*vertex[axis] for axis in axes))/plane[pivot]
                polygon.append(vertex)
            info["polygonM"]=polygon
        loops.append((points,info))

    def contains(polygon, point):
        x, y = point
        inside = False
        for p, q in zip(polygon, polygon[1:] + polygon[:1]):
            if (p[1] > y) != (q[1] > y):
                inside ^= x < p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1])
        return inside

    cavities = [meta for polygon, meta in loops
                if sum(contains(outer, polygon[0]) for outer, other in loops
                       if other["areaMm2"] > meta["areaMm2"]) % 2]
    return {"openVertices": open_vertices, "wallAndCavityContourCount": len(loops),
            "contours": [meta for _,meta in loops], "cavities": cavities}
def q_hash(iri):
    value=0xcbf29ce484222325
    for byte in iri.encode("utf-8"):
        value=((value ^ byte)*0x100000001b3) & 0xffffffffffffffff
    return value & 0x0fffffffffffffff


def rig_children(leaf):
    rig=section_bytes(leaf,0x10)
    assert rig[:4]==b"SKL2"
    version,_,count=unpack_from("<HHH",rig,4)
    assert version==2 and len(rig)>=32+64*count
    entries=dict(unpack_from("<QH",rig,32+64*i) for i in range(count))
    root_id=unpack_from("<Q",rig,32)[0]
    assert root_id==q_hash(ASSET_IRI+"#pelvic-reference-root") and entries[root_id]==65535
    return {iri:entries.get(q_hash(iri))==0 for iri in CAVITIES}


def cavity_iri_gate(leaf, run):
    folder = package_dir()
    string_bytes = section_bytes(leaf,8)
    assert string_bytes.startswith(b"CBLD"), "Missing canonical semantic string table"
    iri_hits = {iri:iri.encode("utf-8") in string_bytes for iri in CAVITIES}
    sections = []
    for name,plane,index,label in PLANES:
        path = folder/"export"/"sections"/f"{name}.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        source = folder/"export"/f"{NAMED_CAVITY_FRAGMENTS[index][1:]}.10d"
        wall_count = doc.get("cut_wall_triangles",0)
        lumen_count = doc.get("lumen_triangles",0)
        picks = [group for group in doc["pick_groups"] if group["surface_region"] == 2]
        sections.append({
            "key":name,"path":path.as_posix(),"displayLabel":label,"plane_abcd":doc["plane_abcd"],
            "offsetM":plane[3],"angleDegrees":SECTION_ANGLES[index],"reason":SECTION_REASONS[index],"rosterSection":ROSTER[index],
            "expectedLumenIri":CAVITIES[index],"source":pin(source),"sourceShaBound":doc["source_sha256"] == sha(source),
            "wall_triangles":wall_count,"lumen_triangles":lumen_count,"lumenPicks":picks,
            "pass":wall_count>=200 and lumen_count>=350 and len(picks)==1
                   and picks[0]["iri"]==CAVITIES[index] and doc["source_sha256"]==sha(source)
                   and all(abs(x-y)<1e-8 for x,y in zip(plane,doc["plane_abcd"])),
        })
    children=rig_children(leaf)
    return {"primary10dFullIris":iri_hits,"primarySkl2Children":children,"sections":sections,
            "pass":all(iri_hits.values()) and all(children.values()) and all(s["pass"] for s in sections)}

def mesh_surface(path):
    quantized,faces,lo,hi = mesh_sections(path)
    points = [tuple(a+(b-a)*q/65535 for q,a,b in zip(p,lo,hi)) for p in quantized]
    return [tuple(points[i] for i in tri) for tri in faces]

def topology_probe(path):
    vertices,faces,lo,hi = mesh_sections(path)
    counts = Counter()
    signs = Counter()
    adjacent = defaultdict(set)
    degenerate = 0
    for f in faces:
        triangle = [vertices[i] for i in f]
        if len(set(triangle))<3:
            degenerate += 1
            continue
        for a,b in zip(triangle,triangle[1:]+triangle[:1]):
            edge = tuple(sorted((a,b)))
            counts[edge] += 1
            signs[edge] += 1 if a<b else -1
            adjacent[a].add(b)
            adjacent[b].add(a)
    unseen = set(adjacent)
    components = []
    lookup = {}
    while unseen:
        root = unseen.pop()
        stack = [root]
        component = [root]
        index = len(components)
        lookup[root] = index
        while stack:
            point=stack.pop()
            fresh = adjacent[point]&unseen
            stack.extend(fresh)
            component.extend(fresh)
            lookup.update((p,index) for p in fresh)
            unseen.difference_update(fresh)
        bounds = [[lo[a]+(hi[a]-lo[a])*func(q[a] for q in component)/65535 for a in range(3)]
                  for func in (min,max)]
        components.append({"vertices":len(component),"boundsM":bounds,"signedVolumeMm3":0.0,
                           "openEdges":0,"nonmanifoldEdges":0,"windingDefects":0})
    for (a,b),count in counts.items():
        comp = components[lookup[a]]
        comp["openEdges"] += count==1
        comp["nonmanifoldEdges"] += count>2
        comp["windingDefects"] += signs[(a,b)]!=0
    for a,b,c in mesh_surface(path):
        q = tuple(round((v-u)*65535/(w-u)) for v,u,w in zip(a,lo,hi))
        cross = (b[1]*c[2]-b[2]*c[1], b[2]*c[0]-b[0]*c[2], b[0]*c[1]-b[1]*c[0])
        components[lookup[q]]["signedVolumeMm3"] += 1e9*sum(x*y for x,y in zip(a,cross))/6
    negative = sum(c["signedVolumeMm3"]<0 for c in components)
    strict = len(components)==7 and negative==6 and degenerate==0 and all(
        not(c["openEdges"] or c["nonmanifoldEdges"] or c["windingDefects"]) for c in components)
    return {"triangles":len(faces),"degenerateTriangles":degenerate,"components":components,
            "negativeComponents":negative,"pass":strict}

# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/

def field_probe(field,scope):
    raw=field.read_bytes()
    version,encoding,count=unpack_from("<HBxI",raw,4)
    assert raw[:4]==b"SDFB" and version in (2,3) and encoding==1
    origin=unpack_from("<3f",raw,12)
    spacing=unpack_from("<3f",raw,24)
    scale=unpack_from("<f",raw,36)[0]
    size=tuple(8*n for n in unpack_from("<3I",raw,40))
    stride=(len(raw)-64)//count
    levels=defaultdict(dict)
    for i in range(count):
        start=64+i*stride
        x,y,z,level=unpack_from("<IIIB",raw,start)
        for j,val in enumerate(unpack_from("<512h",raw,start+64)):
            occupied=bool(raw[start+1088+j//8] & (1 << (j%8)))
            value=val*scale if val else (-scale/4 if occupied else scale/4)
            levels[level][(x*8+j%8,y*8+j//8%8,z*8+j//64)]=value
    top=max(levels)
    factor=2**top
    spacing=tuple(value/factor for value in spacing)
    size=tuple((count-1)*factor+1 for count in size)

    def distance(cell,level=top):
        if level==0:
            return levels[0].get(cell,32767*scale)
        exact=levels[level].get(cell)
        if exact is not None:
            return exact
        weights=[[(v//2,1)] if v%2==0 else [(v//2,.5),(v//2+1,.5)] for v in cell]
        return sum(wx*wy*wz*distance((x,y,z),level-1)
                   for (x,wx),(y,wy),(z,wz) in product(*weights))

    if scope==0:
        anchors=[("basin",world(28,-21,-18)),("brim",world(0,0,0)),("cranial",world(0,20,-5)),
                 ("subuterine-posterior",world(0,-43,-25)),("floor-hall",world(0,-62,-16)),
                 ("outlet",world(0,-73,-13)),("caudal",world(0,-79,-4))]
        walls=[("pubic-rim",world(0,0,65)),("sacral-rim",world(0,0,-66)),("lateral-brim",world(75,0,0))]
    else:
        anchors=[("endocervix",world(0,-62,-2.2)),("internal-os",world(0,-50,3.0)),
                 ("isthmus",world(0,-42,8.4)),("endometrial-body",world(.9,-29,19)),
                 ("fundal-lumen",world(.5,-15,25.8))]
        walls=[("cervical-stroma",world(8,-51,2)),("anterior-myometrium",world(0,-26,34))]
    steps=tuple(tuple(sign*v for v in direction)
                for direction in product((0,1),repeat=3) if any(direction) for sign in (-1,1))

    def cell_at(point):
        return tuple(round((p-o)/d) for p,o,d in zip(point,origin,spacing))
    designated=[(tag,point,cell_at(point)) for tag,point in anchors]
    seed=designated[0][2]
    queue=deque([seed]) if distance(seed)>0 else deque()
    visited=set(queue)
    open_boundary=False
    while queue:
        cell=queue.popleft()
        if any(v in (0,n-1) for v,n in zip(cell,size)):
            open_boundary=True
            if scope==1:
                break
        if scope==0 and open_boundary and all(c in visited for _,_,c in designated):
            break
        for step in steps:
            neighbor=tuple(a+b for a,b in zip(cell,step))
            if all(0<=v<n for v,n in zip(neighbor,size)) and neighbor not in visited and distance(neighbor)>0:
                visited.add(neighbor)
                queue.append(neighbor)
    read=[{"landmark":tag,"pointM":p,"cell":cell,"signedDistanceM":distance(cell),"connected":cell in visited}
          for tag,p,cell in designated]
    witnesses=[]
    for tag,point in walls:
        cell=cell_at(point)
        value=distance(cell)
        witnesses.append({"landmark":tag,"pointM":point,"signedDistanceM":value,"isTissue":value<0})
    boundary_routes=[]
    if scope==0:
        for name,depths,v in (("cranial",range(-6,26,2),-22),("caudal",range(-58,-83,-2),-15)):
            test=[world(0,d,v) for d in depths]
            samples=[{"pointM":p,"signedDistanceM":distance(cell_at(p))} for p in test]
            boundary_routes.append({"opening":name,"samples":samples,"positiveAlongPassage":all(x["signedDistanceM"]>0 for x in samples)})
    return {"cavityIri":CAVITIES[scope],"spacingM":spacing,"latticeSize":size,"refinementLevel":top,"neighbors":14,
            "expectedOpenBoundary":scope==0,"openBoundary":open_boundary,"positiveNodesDiscovered":len(visited),
            "anchors":read,"tissueWitnesses":witnesses,"boundaryRoutes":boundary_routes,
            "pass":open_boundary==(scope==0) and all(x["connected"] for x in read) and all(x["isTissue"] for x in witnesses)
                   and all(x["positiveAlongPassage"] for x in boundary_routes)}


def point_surface_distance(point,surface):
    """Minimum Euclidean distance to oriented native triangles."""
    def sub(a,b):
        return tuple(x-y for x,y in zip(a,b))
    def dot(a,b):
        return sum(x*y for x,y in zip(a,b))
    def segment_distance(a,b):
        ab=sub(b,a)
        fraction=max(0,min(1,dot(sub(point,a),ab)/dot(ab,ab)))
        return sum((p-(x+fraction*d))**2 for p,x,d in zip(point,a,ab))
    closest=float("inf")
    for a,b,c in surface:
        ab,ac,ap=sub(b,a),sub(c,a),sub(point,a)
        d00,d01,d11=dot(ab,ab),dot(ab,ac),dot(ac,ac)
        d20,d21=dot(ap,ab),dot(ap,ac)
        den=d00*d11-d01*d01
        if den>1e-30:
            v=(d11*d20-d01*d21)/den
            w=(d00*d21-d01*d20)/den
            if v>=0 and w>=0 and v+w<=1:
                d=sum((p-(x+v*y+w*z))**2 for p,x,y,z in zip(point,a,ab,ac))
                closest=min(closest,d)
                continue
        closest=min(closest,segment_distance(a,b),segment_distance(b,c),segment_distance(c,a))
    return sqrt(closest)


def same_source_frame(source,combined,tolerance=.000012):
    """Prove oriented native face inclusion despite envelope-specific quantization."""
    def native_points(path):
        raw,faces,lo,hi=mesh_sections(path)
        return [tuple(a+(b-a)*q/65535 for q,a,b in zip(p,lo,hi)) for p in raw],faces
    joint,joint_faces=native_points(combined)
    part,part_faces=native_points(source)
    slots=defaultdict(list)
    def cell(p):
        return tuple(round(x/tolerance) for x in p)
    for i,p in enumerate(joint):
        slots[cell(p)].append(i)
    matches=[]
    distances=[]
    for p in part:
        slots_near=(tuple(a+b for a,b in zip(cell(p),d)) for d in product((-1,0,1),repeat=3))
        candidates=[j for v in slots_near for j in slots[v]]
        if not candidates:
            matches.append(-1)
            distances.append(float("inf"))
            continue
        distance,j=min((sum((a-b)**2 for a,b in zip(p,joint[j])),j) for j in candidates)
        distances.append(sqrt(distance))
        matches.append(j)
    oriented=set()
    for a,b,c in joint_faces:
        oriented.update(((a,b,c),(b,c,a),(c,a,b)))
    matched_faces=sum(tuple(matches[i] for i in f) in oriented for f in part_faces)
    return {"part":pin(source),"combined":pin(combined),"matchedFaces":matched_faces,"sourceFaces":len(part_faces),
            "maxVertexResidualM":max(distances),"quantizationToleranceM":tolerance,
            "pass":matched_faces==len(part_faces) and max(distances)<=tolerance}


def closed_source(path,expected=None):
    topology=topology_probe(path)
    if expected is not None:
        topology["pass"]=len(topology["components"])==expected and not topology["degenerateTriangles"] and all(
            not(row["openEdges"] or row["nonmanifoldEdges"] or row["windingDefects"]) for row in topology["components"])
    q,faces,lo,hi=mesh_sections(path)
    points=[tuple(lo[i]+(hi[i]-lo[i])*p[i]/65535 for i in range(3)) for p in q]
    intersections=surface_pair_screen(points,faces)
    return {"topology":topology,"crossings":intersections,"pass":topology["pass"] and intersections["crossingPairs"]==0}


def geometry_checks(folder,leaf,uterine_source):
    main=closed_source(leaf)
    uterine=closed_source(uterine_source,2)
    registered=same_source_frame(uterine_source,leaf)
    sections=[]
    tissues=[]
    for name,plane,index,_ in PLANES:
        path=leaf if index==0 else uterine_source
        row=cut_contours(mesh_surface(path),plane,retain_points=index==0)
        row.update({"key":name,"pass":row["openVertices"]==0 and len(row["cavities"])==1})
        sections.append(row)
    brim=sections[0]["cavities"][0]["polygonM"]
    points=[]
    for u,v in zip(brim,brim[1:]+brim[:1]):
        if (u[0]<0)!=(v[0]<0):
            f=-u[0]/(v[0]-u[0])
            points.append([a+f*(b-a) for a,b in zip(u,v)])
    conjugate=sqrt(sum((a-b)**2 for a,b in zip(*points))) if len(points)==2 else None
    refs=[("sacral-promontory",-pi/2),("left-sacral-ala",-.92),("left-arcuate-line",-.23),
          ("left-pectineal-line",.74),("posterior-pubic-symphysis",pi/2),
          ("right-pectineal-line",pi-.74),("right-arcuate-line",pi+.23),("right-sacral-ala",pi+.92)]
    marks=[]
    pecten=basin_ring(BELT[7])
    for label,angle in refs:
        index=round((-angle%(2*pi))*len(pecten)/(2*pi))%len(pecten)
        position=pecten[index]
        closest=min(sqrt(sum((a-b)**2 for a,b in zip(p,position))) for p in brim)
        marks.append({"label":label,"authoredBrimLandmarkM":position,"residualToNativeContourM":closest})
    metrics={"obstetricConjugateM":conjugate,"conjugateEndpointsM":sorted(points,key=lambda p:p[2]),
             "transverseDiameterM":max(p[0] for p in brim)-min(p[0] for p in brim),
             "landmarks":marks,"landmarkScope":"Authored geometric stations along a single regional brim wall."}
    for name,plane,_ in EXACT_CONTROLS:
        tissues.append({"key":name,"plane":plane,"leaf":pin(folder/"export"/f"controls/{name}.10d"),
                        "fullSourceContour":cut_contours(mesh_surface(leaf),plane)})
    stages={}
    for member,count in (("baseline-endometrial-layer",2),("stages/ga06-uterine-wall",3),("stages/ga06-gestational-sac-cast",1)):
        stages[member]=closed_source(folder/"export"/f"{member}.10d",count)
    attachments=[]
    pelvic=mesh_surface(folder/"export/pelvic-basin.10d")
    maternal=mesh_surface(uterine_source)
    for name,(origin,end) in ligament_endpoints().items():
        path=folder/"export"/f"ligaments/{name.replace('_','-')}.10d"
        actual=mesh_surface(path)
        gaps=[point_surface_distance(p,surface) for p,surface in ((origin,actual),(end,actual))]
        anchor_gaps=[point_surface_distance(p,surface) for p,surface in ((origin,pelvic),(end,maternal))]
        attachments.append({"ligament":name,"leaf":pin(path),"nativeFrameLandmarksM":[origin,end],
                            "landmarkToLigamentGapM":gaps,"landmarkToNativeAttachmentTissueGapM":anchor_gaps,
                            "pass":max(gaps)<.0015 and max(anchor_gaps)<.000012})
    return {"primary":main,"uterineSectionSource":uterine,"uterineRegistration":registered,"sections":sections,
            "obstetricInlet":metrics,"exactControls":tissues,"stages":stages,"attachments":attachments,
            "pass":all([main["pass"],uterine["pass"],registered["pass"],conjugate is not None and abs(conjugate-.116)<.001,
                        all(s["pass"] for s in sections),all(s["pass"] for s in stages.values()),
                        all(v["residualToNativeContourM"]<.001 for v in marks),
                        all(x["pass"] for x in attachments)])}


def write_handoff(meta,leaf,field,hmc,match,strict,preview,verify_log,cuts,receipt,cavity_gate):
    folder=package_dir()
    paths=[Path(__file__),HERE/"pelvic_profiles.py",HERE/"crossings.py",leaf,field,hmc,strict,
           folder/"semantic-parity.json",folder/"source-register.json",verify_log,receipt,
           folder/"parameter-ledger.json",folder/"validate.log"]
    paths.extend(folder/name for name,_,_ in OVERLAY_INPUTS)
    paths.extend(preview.glob("*-view-assumed.png"))
    for directory in ("geometry","section-sources","supplement-preview","export"):
        paths.extend(p for p in (folder/directory).rglob("*") if p.is_file() and p.suffix!=".lock")
    paths.extend((folder/"repack.vibe",folder/"repack.log"))
    observations=[
        "The maternal pelvic basin has physically open superior and inferior boundaries. The tilted conjugate plane selects its enclosed local cross section.",
        "The baseline endometrial and endocervical conduit is separately sealed in a registered uterine leaf. The sagittal and coronal tissue controls retain the full pelvic assembly and both exact planes.",
        "Paired cardinal and uterosacral bands are registered close-clearance representatives of the cervical support sling. Dynamic kinematics, ligament stiffness and patient-specific insertion shapes are not modeled.",
        "The GA6 context contains a modeled fundal gestational sac. The component by component comparison illustrates separate nominal stages without a serial donor trajectory.",
        "The outer wall is a composite pelvic brim, sidewall and floor envelope with regional bony relief. The bladder, rectum, fornices and complete osseous and fascial anatomy are outside the crop.",
    ]
    write_json(HERE/"producer-handoff.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,"job":JOB,"assetId":ASSET_IRI,
        "producer":PRODUCER,"candidateRun":RUN,"memberKey":f"outputs/{SLUG}.10d","reopenMatch":match,
        "observations":observations,"identity":meta,"sections":cuts,"cavityIriGate":cavity_gate,
        "artifacts":[pin(p.resolve()) for p in dict.fromkeys(paths)],
    })


def main():
    folder=package_dir()
    prepare_overlay(confirm_identity())
    meta,leaf,field,hmc=produce_overlay()
    guard=cavity_iri_gate(leaf,RUN)
    match,strict=reopen_overlay()
    preview=preview_overlay()
    inlet_shot(folder,leaf,hmc)
    for name in ("controls/midsagittal-pelvic-brim-uterus","controls/coronal-cardinal-ligament-sling",
                 "baseline-suspension","baseline-endometrial-layer","stages/ga06-uterine-dissection",
                 "stages/ga06-gestational-sac-cast"):
        source=folder/"export"/f"{name}.10d"
        target=folder/"supplement-preview"/name
        if not target.exists():
            native(folder,["preview","--asset",source,"--out",target],target.with_name(target.name+"-preview.log"))
    verify_log=verify_overlay()
    validation=validate_overlay(leaf)
    sources=[folder/"export"/f"{fragment[1:]}.10d" for fragment in NAMED_CAVITY_FRAGMENTS]
    base_leaf=folder/"geometry"/"export"/"anatomy.10d"
    base_uterus=folder/"geometry"/"export"/"baseline-uterus.10d"
    hashes=[sha256(section_bytes(p,1)).hexdigest() for p in (leaf,sources[0],base_leaf)]
    isolated_hashes=[sha256(section_bytes(p,1)).hexdigest() for p in (sources[1],base_uterus)]
    geometry=geometry_checks(folder,leaf,sources[1])
    fields=[field_probe(folder/"export"/f"{fragment[1:]}.sdfb",i) for i,fragment in enumerate(NAMED_CAVITY_FRAGMENTS)]
    members=[p.relative_to(folder/"export").as_posix() for p in (folder/"export").rglob("*") if p.is_file()]
    contents=verify_hmc_members(hmc,folder/"export",members)
    receipt=folder/"verification.json"
    write_json(receipt,{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "identity":meta,"cavityIriGate":guard,"sharedPrimaryMeshSha256":hashes,"isolatedUterusMeshSha256":isolated_hashes,
        "geometry":geometry,"nativeSignedField":fields,"actualHmcMembers":contents,
        "fieldRecipes":[{"cavityIri":iri,"resolution":56 if i==0 else 48,"paddingM":FIELD_PADDINGS[i],
                         "bandVoxels":4,"refinementBoundsM":REFINEMENT_BOUNDS[i]} for i,iri in enumerate(CAVITIES)],
        "strictReopen":match,"nativeOutputVerify":pin(verify_log),"nativeModelValidate":validation,
    })
    assert match and guard["pass"] and len(set(hashes))==1 and len(set(isolated_hashes))==1, (match,guard,hashes,isolated_hashes)
    assert meta["mesh_triangle_count"]>=4500 and all(meta[k] for k in ("has_holo","has_sdfb","has_cbld","has_skl2")) and not meta["has_aref"]
    assert geometry["pass"],"Geometry validation failed. See verification.json."
    assert all(r["pass"] for r in fields),"Native signed field validation failed. See verification.json."
    if RUN=="canonical":
        write_handoff(meta,leaf,field,hmc,match,strict,preview,verify_log,guard["sections"],receipt,guard)


def section_bytes(path, want):
    data = path.read_bytes()
    table,count = unpack_from("<II",data,56)
    for i in range(count):
        row = table+24*i
        if data[row]==want:
            pos,size=unpack_from("<II",data,row+4)
            return data[pos:pos+size]
    raise ValueError(f"Missing 10D section {want}")


if __name__ == "__main__":
    probe() if "--probe" in sys.argv else main()


