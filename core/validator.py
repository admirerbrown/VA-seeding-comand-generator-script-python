"""Input validation for the standalone core bundle."""

import os
import re
from pathlib import Path
from typing import Optional
from loguru import logger

from .types import ValidationResult, Environment, FileType

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False


class Validator:
    """Handles input validation for the command generator."""

    def __init__(
        self,
        *,
        default_input_dir: Optional[str] = None,
        default_cli_dir: Optional[str] = None,
    ) -> None:
        self.valid_environments = [env.value for env in Environment]
        self.filetype = ""
        self.valid_file_types = [ft.value for ft in FileType]
        self.valid_packages = [r'^INSX$', r'^CAS$', r'^MDPERFSUM$', r'^BMPERFSUM$', r'^GQD$', r'^LAS$']
        self.default_input_dir = (
            default_input_dir
            or os.getenv("VA_CORE_INPUT_DIR")
            or "/home/admirer/Downloads/n8n_input/"
        )
        self.default_cli_dir = (
            default_cli_dir
            or os.getenv("VA_CORE_CLI_DIR")
            or "/home/admirer/Downloads/insx-seeder"
        )

    def validate_inputs(self, filepath: str, environment: str, file_version: str,
                       start_date: Optional[str] = None, end_date: Optional[str] = None,
                       package_ref: Optional[str] = None, is_prod: bool = False) -> ValidationResult:
        """Validate all input parameters."""
        errors = []
        warnings = []

        # Validate inputs
        errors.extend(self._validate_filepath(filepath).errors)
        warnings.extend(self._validate_filepath(filepath).warnings)

        if not self._validate_environment(environment):
            errors.append(f"Invalid environment '{environment}'. Must be one of: {', '.join(self.valid_environments)}")

        version_result = self._validate_file_version(file_version)
        errors.extend(version_result.errors)
        warnings.extend(version_result.warnings)

        if start_date or end_date:
            date_result = self._validate_dates(start_date, end_date)
            errors.extend(date_result.errors)
            warnings.extend(date_result.warnings)

        if package_ref:
            package_result = self._validate_package_ref(package_ref)
            errors.extend(package_result.errors)
            warnings.extend(package_result.warnings)

        # Check Excel file type and enforce requirements
        if PANDAS_AVAILABLE and filepath and Path(filepath).exists():
            self._enforce_file_type_requirements(filepath, start_date, end_date, package_ref, errors, warnings)

        is_valid = len(errors) == 0
        if is_valid:
            logger.info("Input validation passed")
        else:
            logger.error(f"Input validation failed: {errors}")

        return ValidationResult(is_valid=is_valid, errors=errors, warnings=warnings)

    def _validate_filepath(self, filepath: str) -> ValidationResult:
        """Validate file path exists and is accessible."""
        errors = []
        warnings = []

        if not filepath or filepath.strip() == "":
            errors.append("File path is required")
            return ValidationResult(is_valid=False, errors=errors)

        path = Path(filepath)
        if not path.exists():
            errors.append(f"File does not exist: {filepath}")
        elif not path.is_file():
            errors.append(f"Path is not a file: {filepath}")
        elif not os.access(path, os.R_OK):
            errors.append(f"File is not readable: {filepath}")
        elif path.suffix.lower() not in ['.xlsx', '.xls']:
            warnings.append(f"Unexpected file extension: {path.suffix}. Expected .xlsx or .xls")

        return ValidationResult(is_valid=len(errors) == 0, errors=errors, warnings=warnings)

    def _validate_environment(self, environment: str) -> bool:
        """Validate environment parameter."""
        return bool(environment and environment.lower() in self.valid_environments)

    def _validate_file_version(self, file_version: str) -> ValidationResult:
        """Validate file version format."""
        errors = []
        warnings = []

        if not file_version or file_version.strip() == "":
            errors.append("File version is required")
            return ValidationResult(is_valid=False, errors=errors)

        if not re.match(r'^[a-zA-Z0-9._-]+$', file_version):
            warnings.append("File version contains special characters that may cause issues")
        if not re.search(r'\d', file_version):
            warnings.append("File version should contain at least one number")

        return ValidationResult(is_valid=len(errors) == 0, errors=errors, warnings=warnings)

    def _validate_dates(self, start_date: Optional[str], end_date: Optional[str]) -> ValidationResult:
        """Validate date parameters."""
        errors = []
        warnings = []

        if (start_date and not end_date) or (not start_date and end_date):
            warnings.append("Both start_date and end_date should be provided together")

        if start_date and end_date:
            date_pattern = re.compile(r'^\d{4}$')
            if not date_pattern.match(start_date):
                errors.append(f"Invalid start_date format: {start_date}. Expected exactly 4 digits (YYMM format, e.g., 2508)")
            if not date_pattern.match(end_date):
                errors.append(f"Invalid end_date format: {end_date}. Expected exactly 4 digits (YYMM format, e.g., 2508)")

            # Validate year range (00-30 = 2000-2030)
            if date_pattern.match(start_date):
                start_year = int(start_date[:2])
                start_month = int(start_date[2:])
                if not (0 <= start_year <= 30):
                    errors.append(f"Invalid start_date year: {start_year}. Year must be between 2000-2030 (00-30)")
                if not (1 <= start_month <= 12):
                    errors.append(f"Invalid start_date month: {start_month}. Month must be between 01-12")

            if date_pattern.match(end_date):
                end_year = int(end_date[:2])
                end_month = int(end_date[2:])
                if not (0 <= end_year <= 30):
                    errors.append(f"Invalid end_date year: {end_year}. Year must be between 2000-2030 (00-30)")
                if not (1 <= end_month <= 12):
                    errors.append(f"Invalid end_date month: {end_month}. Month must be between 01-12")

            if date_pattern.match(start_date) and date_pattern.match(end_date) and start_date > end_date:
                errors.append("start_date must be before end_date")

        return ValidationResult(is_valid=len(errors) == 0, errors=errors, warnings=warnings)

    def _validate_package_ref(self, package_ref: str) -> ValidationResult:
        """Validate package reference parameter."""
        errors = []
        warnings = []

        if not package_ref or package_ref.strip() == "":
            errors.append("Package reference cannot be empty if provided")
            return ValidationResult(is_valid=False, errors=errors)

        clean_ref = package_ref.strip().upper()

        # Split by comma and validate each package
        packages = [pkg.strip() for pkg in clean_ref.split(',') if pkg.strip()]

        if not packages:
            errors.append("Package reference cannot be empty if provided")
            return ValidationResult(is_valid=False, errors=errors)

        # Validate each package in the list
        invalid_packages = []
        for pkg in packages:
            is_valid = any(re.match(pattern, pkg) for pattern in self.valid_packages)
            if not is_valid:
                invalid_packages.append(pkg)

        if invalid_packages:
            errors.append(f"Invalid package(s): {', '.join(invalid_packages)}. Supported packages: INSX, CAS, MDPERFSUM, BMPERFSUM, GQD, LAS")

        return ValidationResult(is_valid=len(errors) == 0, errors=errors, warnings=warnings)

    def _enforce_file_type_requirements(self, filepath: str, start_date: Optional[str],
                                      end_date: Optional[str], package_ref: Optional[str],
                                      errors: list, warnings: list):
        """Enforce seeding requirements based on file type."""
        try:
            excel_file = pd.ExcelFile(filepath)
            has_meta = any('meta' in name.lower() for name in excel_file.sheet_names)

            if has_meta:
                self.filetype = 'Hist'
                
                warnings.append("Historical data file detected (meta tab found)")
                if not (start_date and end_date):
                    errors.append("Historical data file detected - both start_date and end_date are required")
            else:
                self.filetype = "structure"
                warnings.append("Structure file detected (no meta tab)")
                if not package_ref:
                    errors.append("Structure file detected - package_ref is required")

        except Exception as e:
            warnings.append(f"Could not analyze Excel file structure: {str(e)}")

    def validate_from_string(self, input_string: str, folder_path: Optional[str] = None) -> dict:
        """Parse and validate input from string format with auto-generated defaults."""
        parsed = {}
        target_dir = folder_path or self.default_input_dir

        # Validation constants
        valid_keys = ['env', 'package_ref', 'start_date', 'end_date', 'is_prod']

        # Split by comma and process each part
        parts = [part.strip() for part in input_string.split(',') if part.strip()]

        for part in parts:
            if '=' in part:
                # Standard key=value format
                key, value = part.split('=', 1)  # Split only on first =
                key = key.strip()
                value = value.strip()

                if key not in valid_keys:
                    raise ValueError(f"Invalid key '{key}'. Valid keys are: {', '.join(valid_keys)}")
                
                # Handle boolean flags
                if key == 'is_prod':
                    parsed[key] = value.lower() in ('true', '1', 'yes', 'on') if value else True
                else:
                    parsed[key] = value
            elif part:
                # Standalone value - could be a package_ref or a boolean flag
                if part.lower() in ['is_prod']:
                    # Handle boolean flags
                    parsed['is_prod'] = True
                else:
                    # Must be a valid package_ref
                    clean_part = part.upper()
                    is_valid = any(re.match(pattern, clean_part) for pattern in self.valid_packages)
                    if not is_valid:
                        raise ValueError(f"Invalid input value: [{part}]. Supported packages: INSX, CAS, MDPERFSUM, BMPERFSUM, GQD, LAS")

                    if 'package_ref' not in parsed:
                        parsed['package_ref'] = clean_part
                    else:
                        parsed['package_ref'] += ',' + clean_part

        # Set defaults (from JavaScript version)
        if 'env' not in parsed:
            parsed['env'] = "dev"

        if 'is_prod' not in parsed:
            parsed['is_prod'] = False

        if 'file_version' not in parsed:
            # Auto-generate file version in YYMMDD format (from JavaScript version)
            from datetime import datetime
            now = datetime.now()
            yy = str(now.year)[-2:]  # Last 2 digits of year
            mm = str(now.month).zfill(2)  # Zero-pad month
            dd = str(now.day).zfill(2)    # Zero-pad day
            parsed['file_version'] = f"{yy}{mm}{dd}"

        # Validate parsed values using existing validation methods
        if 'start_date' in parsed or 'end_date' in parsed:
            date_result = self._validate_dates(parsed.get('start_date'), parsed.get('end_date'))
            if not date_result.is_valid:
                raise ValueError(f"Date validation failed: {', '.join(date_result.errors)}")

        if 'package_ref' in parsed:
            package_result = self._validate_package_ref(parsed['package_ref'])
            if not package_result.is_valid:
                raise ValueError(f"Package validation failed: {', '.join(package_result.errors)}")

        # Validate directory
        if not os.path.exists(target_dir):
            raise ValueError(f"Directory does not exist: {target_dir}")

        files = os.listdir(target_dir)
        if not files:
            raise ValueError(f"Directory is empty: {target_dir}")

        # Find Excel files
        excel_files = [f for f in files if f.lower().endswith(('.xlsx', '.xls'))]
        if not excel_files:
            raise ValueError(f"No Excel files found in directory: {target_dir}")
        
        

        # Build output (matching JavaScript structure)
        output = {
            'dir_path': target_dir,
            'env': parsed['env'],
            'fileVersion': parsed['file_version'],  # Match JavaScript naming
            'excel_files': excel_files
        }
        
        

        # Handle multiple package_refs (reuse validated and split packages from _validate_package_ref)
        if 'package_ref' in parsed:
            # Since _validate_package_ref already validates and splits, we can safely split again
            # But to avoid duplication, we'll use the same splitting logic consistently
            clean_ref = parsed['package_ref'].strip().upper()
            output['package_ref'] = [pkg.strip() for pkg in clean_ref.split(',') if pkg.strip()]

        # Optional fields
        if 'start_date' in parsed:
            output['start_date'] = parsed['start_date']
        if 'end_date' in parsed:
            output['end_date'] = parsed['end_date']
        if 'is_prod' in parsed:
            output['is_prod'] = parsed['is_prod']
            
        if excel_files:
            first_file_path = os.path.join(target_dir, excel_files[0])
            
            # This sets self.filetype to "Hist" or "structure"
            warnings = []
            errors = []
            self._enforce_file_type_requirements(
                first_file_path, 
                parsed.get('start_date'), 
                parsed.get('end_date'), 
                parsed.get('package_ref'), 
                errors, 
                warnings
            )
            
            # Check for validation errors (same as CLI)
            if errors:
                raise ValueError(f"Input validation failed: {errors}")

        output['filetype'] = self.filetype
        return output


if __name__ == "__main__":
    import argparse
    import json
    import sys
    
    parser = argparse.ArgumentParser()
    parser.add_argument('input_args', nargs='*', 
                       help='Input arguments: can be key=value pairs or standalone flags')
    
    # parser.add_argument('--dir_path', required=True)
    parser.add_argument('--env')  # Optional - use existing default logic
    parser.add_argument('--package_ref')
    parser.add_argument('--start_date')
    parser.add_argument('--end_date')
    parser.add_argument('--is_prod', action='store_true', help='Production environment flag')
    
    args = parser.parse_args()
    validator = Validator()
    filepath = validator.default_cli_dir
    
    try:
        # Build input string from command line args (leverage existing parsing logic)
        input_parts = []
        if args.env:
            input_parts.append(f"env={args.env}")
        if args.package_ref:
            input_parts.append(f"package_ref={args.package_ref}")
        if args.start_date:
            input_parts.append(f"start_date={args.start_date}")
        if args.end_date:
            input_parts.append(f"end_date={args.end_date}")
        if args.is_prod:
            input_parts.append("is_prod")
        
        # Add any positional arguments (for n8n compatibility)
        for arg in args.input_args:
            if '=' in arg:
                # key=value format
                input_parts.append(arg)
            else:
                # standalone value
                input_parts.append(arg)
        
        # Use the combined input parts
        input_string = ','.join(input_parts) if input_parts else ""
            
        result = validator.validate_from_string(input_string, filepath)
        
        
        # Output the validated data
        output = {
            "success": True,
            "validated_data": result
        }
        # print(json.dumps(output, indent=2))
        print(json.dumps(output, indent=2, ensure_ascii=False))
        
    except ValueError as e:
        print(json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)) 
    except Exception as e:
        print(json.dumps({
            "success": False,
            "error": f"Unexpected error: {str(e)}"
        }, ensure_ascii=False)) 

