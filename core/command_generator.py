"""Command generation for the standalone core bundle."""

import pandas as pd
import os
import argparse
import json
from pathlib import Path
from typing import Dict, Any, List
from loguru import logger
from .helpers import extract_metadata_from_dataframe, extract_package_ref_from_meta


class CommandGenerator:
    """Generates commands based on file type and metadata."""

    def __init__(self, *, workbook, env, start_date=None, end_date=None, fileversion=None, package_ref=None, quiet=False):
        """
        Initialize CommandGenerator with workbook and default parameters.

        Args:
            workbook: Excel workbook object (pandas ExcelFile or similar)
            env: Environment (dev, prod, etc.)
            start_date: Start date (default None)
            end_date: End date (default None)
            fileversion: File version date string (default None)
            package_ref: Package reference (default None)
            quiet: If True, suppress logging output (default False)
        """
        self.workbook = workbook
        self.start_date = start_date
        self.end_date = end_date
        self.fileversion = fileversion
        self.package_ref = package_ref
        self.file_type = None
        self.clientRef= 'HC'
        self.assetRef=None
        self.env = env
        self.hist_types = ['CAS','INSX','BMPERFSUM','MDPERFSUM']
        self.quiet = quiet

    def _log(self, level, message, *args, **kwargs):
        """Conditionally log message based on quiet flag."""
        if not self.quiet:
            getattr(logger, level)(message, *args, **kwargs)

    def processWorkbook(self):
        """
        Process Excel workbook(s) from path and extract metadata from meta sheets.

        The workbook parameter can be either:
        - A single Excel file path
        - A directory containing Excel files

        Returns:
            Dict containing processed metadata and commands for single file,
            or List of dicts for multiple files
        """
        path = Path(self.workbook)

        if path.is_file():
            # Process single Excel file
            return self._process_single_workbook(path)
        elif path.is_dir():
            # Process all Excel files in directory
            excel_files = list(path.glob('*.xlsx')) + list(path.glob('*.xls'))
            if not excel_files:
                return {
                    'error': f'No Excel files found in directory: {self.workbook}',
                    'processed': False,
                    'files_found': 0
                }

            results = []
            for excel_file in excel_files:
                result = self._process_single_workbook(excel_file)
                result['filename'] = excel_file.name
                results.append(result)

            return {
                'results': results,
            }
        else:
            return {
                'error': f'Path does not exist: {self.workbook}',
                'processed': False
            }
            
    def fetch_cmd(self, entity_sheet, file_path=None):
        """
        Generate commands based on file type and parameters.

        Args:
            entity_sheet: Entity sheet data
            file_path: Path to the specific file (optional, defaults to self.workbook)

        Returns:
            Dictionary with generated commands
            
        """
        
        # Use the specific file path if provided, otherwise use the workbook path
        filepath = file_path or self.workbook
        
        ref = self._extract_entity_ref(entity_sheet, self.file_type)
        security_ref = None
        if isinstance(ref, (list, tuple)):
            entity_ref = ref[0] if len(ref) > 0 else None
            security_ref = ref[1] if len(ref) > 1 else None
        else:
            entity_ref = ref
        
        if self.file_type == 'CAS':
            entity_ref = ref
            # print(entity_ref,'line99')
            
        if entity_ref is None:
            # no entityRef extracted; skip assetRef extraction
            return None

        # Safely split the entityRef and take the first two segments to form assetRef
        parts = str(entity_ref).split('-')
        if len(parts) >= 2:
            self.assetRef = '-'.join(parts[:2])

        if self.assetRef is not None:
            # prefer an existing package_ref; if missing and file_type is CAS, default to 'CAS'
            # print(self.assetRef, "line121", self.package_ref)
            
            pkgRef = self.package_ref if self.file_type=='INSX' else ( str(self.package_ref).split('-')[-1])
           
            # only use the last part of the original package_ref if not INSX seeding
            if pkgRef and not self.package_ref:
                self.package_ref = pkgRef

            # CAS: build CAS command set only when pkgRef == 'CAS'
            if self.file_type != 'INSX':
                # compute a variant fileversion for downstream CAS steps by appending the asset prefix
                asset_prefix = str(self.assetRef).split('-')[0] if self.assetRef else ''
                
                if self.file_type == 'BMPERFSUM':
                    self.clientRef = self.assetRef.split('-')[0]
                
                new_fileversion = f"{self.fileversion}-{asset_prefix}" if asset_prefix else str(self.fileversion)
                # print(self.assetRef, self.file_type, 'line141')
                commands = {
                    "add_hist": f"node dist/esm/nag-seeding-tools.js hist add_hist --package_ref={pkgRef} --client_ref={self.clientRef} --asset_ref={self.assetRef} --env={self.env} --file_version={new_fileversion} --start_date={self.start_date} --end_date={self.end_date} --filepath=\"{filepath}\" --skip_cache_refresh",
                    "cleanup_splits": f"node dist/esm/nag-seeding-tools.js hist cleanup_splits --package_ref={pkgRef} --client_ref={self.clientRef} --asset_ref={self.assetRef} --env={self.env} --file_version={new_fileversion} --start_date={self.start_date} --end_date={self.end_date} --skip_cache_refresh",
                    "generate_splits": f"node dist/esm/nag-seeding-tools.js hist generate_splits --package_ref={pkgRef} --client_ref={self.clientRef} --asset_ref={self.assetRef} --env={self.env} --file_version={new_fileversion} --start_date={self.start_date} --end_date={self.end_date}",
                    "import_to_dev": f"node dist/esm/nag-seeding-tools.js hist import_splits --package_ref={pkgRef} --client_ref={self.clientRef} --asset_ref={self.assetRef} --env={self.env} --file_version={new_fileversion} --start_date={self.start_date} --end_date={self.end_date}",
                    "import_to_prod": f"node dist/esm/nag-seeding-tools.js hist import_splits --package_ref={pkgRef} --client_ref={self.clientRef} --asset_ref={self.assetRef} --env=prod --production --file_version={new_fileversion} --start_date={self.start_date} --end_date={self.end_date}"
                }
                # print(commands)
                return commands

            elif self.file_type == 'INSX' and pkgRef:
                sec_ref_postFix = None
                if security_ref:
                    try:
                        sec_ref_postFix = str(security_ref).split('-')[-1]
                    except Exception:
                        sec_ref_postFix = None

                new_fileversion = f"{self.fileversion}-{sec_ref_postFix}" if sec_ref_postFix else str(self.fileversion)

                commands = {
                    "add_cinx": f"node dist/esm/nag-seeding-tools.js hist add_cinx --env={self.env} --client_ref={self.clientRef} --package_ref={pkgRef} --asset_ref={self.assetRef} --file_version={new_fileversion} --filepath=\"{filepath}\"",
                    "import_to_dev": f"node dist/esm/nag-seeding-tools.js hist import_vinx --env={self.env} --client_ref={self.clientRef} --package_ref={pkgRef} --asset_ref={self.assetRef} --file_version={new_fileversion}",
                    "import_to_prod": f"node dist/esm/nag-seeding-tools.js hist import_vinx --env=prod --production --client_ref={self.clientRef} --package_ref={pkgRef} --asset_ref={self.assetRef} --file_version={new_fileversion}"
                }
                # print(commands)
                return commands # show primary INSX command
      
        
    def _extract_entity_ref(self,entity_sheet, file_type):
        self._log('debug', f"Extracting entity ref for {file_type}")
        entity_ref = None
        try:
            if file_type == 'INSX':
                # meta_data is the flattened metadata dict
                entity_ref = extract_package_ref_from_meta(entity_sheet, 'entityRef')
                securityRef = extract_package_ref_from_meta(entity_sheet, 'securityRef')
                
                return [entity_ref,securityRef]
    
            elif file_type == 'CAS':
                entity_ref = extract_package_ref_from_meta(entity_sheet, 'entityRef')
            elif file_type == 'BMPERFSUM':
                entity_ref = extract_package_ref_from_meta(entity_sheet, 'entityRef')
    
        except Exception as e:
            self._log('exception', f"Error extracting entity ref for {file_type}: {e}")

        return entity_ref
        

    def _process_single_workbook(self, file_path: Path,):
        """
        Process a single Excel workbook file.

        Args:
            file_path: Path to the Excel file
            start_date: Start date parameter
            end_date: End date parameter
            fileversion: File version parameter
            package_ref: Package reference parameter

        Returns:
            Dict containing processed metadata and commands
        """
        result = {
            'filepath': str(file_path),
            'fileversion': self.fileversion,
            'env': self.env,
            'asset_ref': self.assetRef,
            'file_type':self.file_type,
            'error': '',
            'commands': []
        }

        try:
            # Load the Excel file
            self._log('debug', f"Loading Excel file: {file_path}")
            workbook = pd.ExcelFile(file_path)

            # Check if workbook has sheets
            sheet_names = workbook.sheet_names
    

            # Look for meta / valuation / return_1m sheets
            meta_sheet = None
            valuation_sheet = None
            return_1m_sheet = None
            
            for sheet_name in sheet_names:
                if 'meta' in sheet_name.lower() or '<meta>' in sheet_name.lower():
                    meta_sheet = sheet_name
                    # print ('meta sheet found: line 233')
                if 'valuation' in sheet_name.lower() or 'valuation | me' in sheet_name.lower():
                    valuation_sheet = sheet_name
                if 'return' in sheet_name.lower() or 'return | 1M' in sheet_name.lower():
                    return_1m_sheet = sheet_name

            # local helper to process a sheet 
            def process_sheet_local(sheet_name: str, set_package_ref: bool, expected_file_type: str):
                try:
                    df = workbook.parse(sheet_name)
                    sheet_data = extract_metadata_from_dataframe(df)

                    if set_package_ref:
                        # meta sheet: extract package_ref and store metadata
                        self.package_ref = extract_package_ref_from_meta(sheet_data, 'packageRef')
                        # print(self.package_ref, 'line 247')
    
                        self.file_type = self.package_ref.split('-')[-1] if self.package_ref else None
                        # print(self.file_type, 'line 247')
                   

                    # if we have a package_ref and file_type matches expected, generate commands
                    if self.package_ref is not None and self.file_type in self.hist_types:
                        print(self.file_type, expected_file_type, 'line 267')
                        if self.file_type:
                            self._log('debug', f"Generating {self.file_type} Commands ")
                            # print(f"Generating {self.file_type} Commands ")
                            entity_sheet = sheet_data
                            commands = self.fetch_cmd(entity_sheet, str(file_path))
                            if commands:
                                result['commands'] = commands
                                result['asset_ref'] = self.assetRef
                                result['file_type'] = self.file_type
                                result['processed'] = True
                            else:
                                result['error'] = 'No entity reference found in Excel file'
                              

                except Exception as e:
                    # preserve previous behavior: record meta error and flag absence of meta when appropriate
                    result['meta_error'] = str(e)
                    if set_package_ref:
                        result['has_meta'] = False

            if meta_sheet:
                process_sheet_local(meta_sheet, set_package_ref=True, expected_file_type=self.file_type)
                # print('expected_file_type:', self.file_type)
                
        
            if valuation_sheet:
                process_sheet_local(valuation_sheet, set_package_ref=False, expected_file_type='CAS')
                
            if return_1m_sheet:
                process_sheet_local(return_1m_sheet, set_package_ref=False, expected_file_type=self.file_type)
            else:
                result['has_meta'] = False

        except Exception as e:
            result['error'] = str(e)
            result['processed'] = False

        return result


def main():
    """Simple command line interface for CommandGenerator."""
    parser = argparse.ArgumentParser(description='Process Excel workbooks')
    parser.add_argument('--dir_path', help='Path to workbook or directory')
    parser.add_argument('--env', required=True, help='Environment')
    parser.add_argument('--fileVersion', help='File version')
    parser.add_argument('--package_ref', help='Package reference')
    parser.add_argument('--start_date', help='Start date')
    parser.add_argument('--end_date', help='End date')

    args = parser.parse_args()

    generator = CommandGenerator(
        workbook=args.dir_path,
        env=args.env,
        start_date=args.start_date,
        end_date=args.end_date,
        fileversion=args.fileVersion,
        package_ref=args.package_ref,
        quiet=True  # Suppress logging when run as script, output only JSON
    )
    result = generator.processWorkbook()
    # print(result,'line301')
    return result



if __name__ == "__main__":
    result = main()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
