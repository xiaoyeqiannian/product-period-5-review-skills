#!/usr/bin/env python3
"""Final offline gate for runtime output identity and contract completeness."""
from __future__ import annotations
import argparse, json, os, re, sys, struct
PLACEHOLDER = re.compile(r"^(?:EXAMPLE-|TBD$|runtime-assigned$|unknown$)", re.I)

def find_contract(case):
    """Accept the runtime's top-level or one-level nested contract shape."""
    if isinstance(case.get('output_contract'), dict):
        return case['output_contract']
    for value in case.values():
        if isinstance(value, dict) and isinstance(value.get('output_contract'), dict):
            return value['output_contract']
    return None

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--case',required=True); ap.add_argument('--output-dir',required=True); a=ap.parse_args()
    errors=[]
    # Check the delivery boundary before reading result.json or enumerating
    # output files. A missing runtime mount must produce a stable structured
    # failure, even when the case path is also unavailable.
    output_dir = os.path.abspath(a.output_dir)
    if not os.path.isdir(output_dir):
        errors.append('output directory is missing')
        print(json.dumps({'ok': False, 'case_id': None, 'errors': errors}, ensure_ascii=False))
        return 1
    try:
        with open(a.case,encoding='utf-8') as f: case=json.load(f)
    except (OSError,json.JSONDecodeError) as e:
        print(json.dumps({'ok':False,'errors':[f'cannot read case: {e}']})); return 2
    rp=os.path.join(output_dir,'result.json')
    try:
        with open(rp,encoding='utf-8') as f: result=json.load(f)
    except (OSError,json.JSONDecodeError) as e:
        print(json.dumps({'ok':False,'errors':[f'cannot read result.json: {e}']})); return 2
    expected=str(case.get('case_id','')); actual=str(result.get('case_id',''))
    if not expected or PLACEHOLDER.match(expected): errors.append('runtime case.json has no real case_id')
    if actual != expected or PLACEHOLDER.match(actual): errors.append('result.json case_id does not match the real runtime case_id')
    contract=find_contract(case)
    if not isinstance(contract,dict) or not contract: errors.append('case.json output_contract is missing or empty')
    else:
        file_contract_keys = {'requiredFiles', 'required_files', 'requireAllFormats'}
        errors.extend(f'result.json is missing output_contract field: {k}'
                      for k in contract if k not in file_contract_keys and k not in result)
        # Some runtime contracts declare files in addition to JSON fields. Check
        # those paths inside the output directory so a structurally valid result
        # cannot hide a missing required preview or editable artifact.
        required = contract.get('requiredFiles', contract.get('required_files', []))
        if not isinstance(required, list):
            errors.append('output_contract.requiredFiles must be an array when present')
            required = []
        for item in required:
            rel = item if isinstance(item, str) else (item.get('path') if isinstance(item, dict) else None)
            if not isinstance(rel, str) or not rel.strip():
                errors.append('output_contract contains an invalid requiredFiles entry')
                continue
            rel = rel.strip()
            output_root = output_dir
            candidate = os.path.abspath(os.path.join(output_root, rel))
            root = output_root + os.sep
            if not candidate.startswith(root) or os.path.isabs(rel):
                errors.append(f'requiredFiles path escapes output directory: {rel}')
                continue
            # A symlink can pass isfile while resolving to an artifact outside
            # the submitted directory. Validate the canonical target as well.
            real_root = os.path.realpath(output_root)
            real_candidate = os.path.realpath(candidate)
            if not real_candidate.startswith(real_root + os.sep):
                errors.append(f'requiredFiles target escapes output directory: {rel}')
            elif os.path.islink(candidate):
                errors.append(f'required output file must not be a symlink: {rel}')
            elif not os.path.isfile(candidate):
                errors.append(f'required output file is missing: {rel}')
            else:
                # A declared preview must be a real file of the declared type,
                # not an empty placeholder with a convenient extension.
                suffix = os.path.splitext(rel)[1].lower()
                try:
                    with open(candidate, 'rb') as fh:
                        head = fh.read(32)
                    if suffix == '.pdf' and not head.startswith(b'%PDF-'):
                        errors.append(f'required PDF preview is not a PDF: {rel}')
                    elif suffix == '.png':
                        if not head.startswith(b'\x89PNG\r\n\x1a\n'):
                            errors.append(f'required PNG preview is not a PNG: {rel}')
                        elif len(head) < 24 or struct.unpack('>II', head[16:24]) == (0, 0):
                            errors.append(f'required PNG preview has invalid dimensions: {rel}')
                except OSError as exc:
                    errors.append(f'required output file cannot be read: {rel}: {exc}')
        formats = contract.get('requireAllFormats')
        if formats is not None:
            if not isinstance(formats, list) or not all(isinstance(x, str) and x.strip() for x in formats):
                errors.append('output_contract.requireAllFormats must be an array of non-empty strings')
            else:
                present = {os.path.splitext(name)[1].lower().lstrip('.')
                           for name in os.listdir(a.output_dir)
                           if os.path.isfile(os.path.join(output_dir, name))}
                for fmt in formats:
                    normalized = fmt.strip().lower().lstrip('.')
                    if normalized not in present:
                        errors.append(f'required output format is missing: {normalized}')
    print(json.dumps({'ok':not errors,'case_id':actual or None,'errors':errors},ensure_ascii=False))
    return 0 if not errors else 1
if __name__=='__main__': sys.exit(main())
