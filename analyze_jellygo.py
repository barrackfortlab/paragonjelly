#!/usr/bin/env python3
"""
Script to analyze JellyGo decompiled ActionScript Assembly files
and create class mappings to understand the game structure.
"""

import os
import re
from collections import defaultdict
from pathlib import Path

class ASASMAnalyzer:
    def __init__(self, source_dir):
        self.source_dir = Path(source_dir)
        self.classes = {}  # class_name -> class_info
        self.scripts = {}  # script_name -> script_info
        self.methods = {}  # method_name -> method_info
        self.class_hierarchy = defaultdict(list)  # parent -> [children]
        self.class_references = defaultdict(set)  # class -> set of referenced classes
        
    def analyze_all(self):
        """Analyze all .asasm files in the source directory."""
        print(f"Analyzing files in {self.source_dir}...")
        
        asasm_files = list(self.source_dir.rglob("*.asasm"))
        print(f"Found {len(asasm_files)} .asasm files")
        
        for filepath in asasm_files:
            self.analyze_file(filepath)
            
        print(f"\nAnalysis complete!")
        print(f"  - Classes found: {len(self.classes)}")
        print(f"  - Scripts found: {len(self.scripts)}")
        
    def analyze_file(self, filepath):
        """Analyze a single .asasm file."""
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception as e:
            print(f"Error reading {filepath}: {e}")
            return
            
        rel_path = filepath.relative_to(self.source_dir)
        
        # Determine file type from path or content
        if '.class.' in str(filepath) or content.strip().startswith('class'):
            self.analyze_class_file(content, rel_path)
        elif '.script.' in str(filepath) or content.strip().startswith('script'):
            self.analyze_script_file(content, rel_path)
        elif '.method.' in str(filepath) or content.strip().startswith('method'):
            self.analyze_method_file(content, rel_path)
        elif content.strip().startswith('#version') or content.strip().startswith('program'):
            self.analyze_main_file(content, rel_path)
            
    def analyze_class_file(self, content, rel_path):
        """Analyze a class definition file."""
        # Extract class name
        class_match = re.search(r'instance\s+QName\(PackageNamespace\("([^"]*)"\),\s*"([^"]*)"\)', content)
        if not class_match:
            return
            
        package_ns = class_match.group(1)
        class_name = class_match.group(2)
        full_class_name = f"{package_ns}:{class_name}" if package_ns else class_name
        
        # Extract parent class (extends)
        extends_match = re.search(r'extends\s+QName\(PackageNamespace\("([^"]*)"\),\s*"([^"]*)"\)', content)
        parent_class = None
        if extends_match:
            parent_pkg = extends_match.group(1)
            parent_name = extends_match.group(2)
            parent_class = f"{parent_pkg}:{parent_name}" if parent_pkg else parent_name
            if parent_class:
                self.class_hierarchy[parent_class].append(full_class_name)
                
        # Extract interfaces (implements)
        implements_matches = re.findall(r'interface\s+QName\(PackageNamespace\("([^"]*)"\),\s*"([^"]*)"\)', content)
        interfaces = [f"{pkg}:{name}" if pkg else name for pkg, name in implements_matches]
        
        # Extract traits (methods, slots, etc.)
        traits = []
        
        # Method traits
        method_traits = re.findall(r'trait\s+method\s+QName\([^)]+,\s*"([^"]+)"\)', content)
        traits.extend([('method', m) for m in method_traits])
        
        # Slot traits (properties/fields)
        slot_traits = re.findall(r'trait\s+slot\s+QName\([^)]+,\s*"([^"]+)"\)\s+type\s+QName\(PackageNamespace\("([^"]*)"\),\s*"([^"]*)"\)', content)
        traits.extend([('slot', f"{pkg}:{name}" if pkg else name) for _, pkg, name in slot_traits])
        
        # Extract references to other classes
        refs = set()
        ref_matches = re.findall(r'QName\(PackageNamespace\("([^"]*)"\),\s*"([^"]*)"\)', content)
        for pkg, name in ref_matches:
            if pkg and name and pkg not in ['', 'flash.display', 'flash.events', 'flash.utils', 'String', 'int', 'Number', 'Boolean', 'void', 'Object', 'Array', 'Vector']:
                refs.add(f"{pkg}:{name}")
        self.class_references[full_class_name].update(refs)
        
        self.classes[full_class_name] = {
            'file': str(rel_path),
            'package': package_ns,
            'name': class_name,
            'extends': parent_class,
            'interfaces': interfaces,
            'traits': traits,
            'references': refs
        }
        
    def analyze_script_file(self, content, rel_path):
        """Analyze a script definition file."""
        # Extract script class name
        init_match = re.search(r'initproperty\s+QName\(PackageNamespace\("([^"]*)"\),\s*"([^"]*)"\)', content)
        if init_match:
            package_ns = init_match.group(1)
            script_name = init_match.group(2)
            full_name = f"{package_ns}:{script_name}" if package_ns else script_name
            
            self.scripts[full_name] = {
                'file': str(rel_path),
                'package': package_ns,
                'name': script_name
            }
            
    def analyze_method_file(self, content, rel_path):
        """Analyze a standalone method file."""
        # Extract method info from filename
        filename = rel_path.name
        method_match = re.match(r'(.+)\.method\.asasm', filename)
        if method_match:
            method_name = method_match.group(1)
            self.methods[method_name] = {
                'file': str(rel_path),
                'name': method_name
            }
            
    def analyze_main_file(self, content, rel_path):
        """Analyze the main program file."""
        # Extract includes to understand structure
        includes = re.findall(r'#include\s+"([^"]+)"', content)
        print(f"Main file {rel_path} includes {len(includes)} files")
        
    def generate_mapping_report(self, output_file="class_mappings.txt"):
        """Generate a comprehensive mapping report."""
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("JELLYGO CLASS MAPPING REPORT\n")
            f.write("=" * 80 + "\n\n")
            
            # Section 1: Class Hierarchy
            f.write("\n" + "=" * 80 + "\n")
            f.write("1. CLASS HIERARCHY\n")
            f.write("=" * 80 + "\n\n")
            
            # Find root classes (those that don't extend anything in our known classes)
            all_parents = set(self.class_hierarchy.keys())
            all_children = set()
            for children in self.class_hierarchy.values():
                all_children.update(children)
                
            root_classes = [c for c in self.classes.keys() if c not in all_children]
            
            def print_tree(class_name, indent=0):
                prefix = "  " * indent
                if class_name in self.classes:
                    info = self.classes[class_name]
                    f.write(f"{prefix}{class_name}\n")
                    f.write(f"{prefix}  File: {info['file']}\n")
                    if info['extends']:
                        f.write(f"{prefix}  Extends: {info['extends']}\n")
                else:
                    f.write(f"{prefix}{class_name} (external)\n")
                    
                if class_name in self.class_hierarchy:
                    for child in sorted(self.class_hierarchy[class_name]):
                        print_tree(child, indent + 1)
                        
            # Print trees starting from common Flash roots
            flash_roots = [
                "flash.display:MovieClip",
                "flash.display:Sprite", 
                "flash.display:DisplayObject",
                "flash.events:EventDispatcher",
                "Object"
            ]
            
            for root in flash_roots:
                if root in self.class_hierarchy:
                    f.write(f"\n--- {root} ---\n")
                    for child in sorted(self.class_hierarchy[root]):
                        print_tree(child, 1)
                        
            # Orphan classes (not in any tree)
            processed = set()
            for root in flash_roots:
                processed.add(root)
                if root in self.class_hierarchy:
                    self._collect_descendants(root, processed)
                    
            orphans = [c for c in self.classes.keys() if c not in processed]
            if orphans:
                f.write("\n--- Orphan Classes (no known parent) ---\n")
                for orphan in sorted(orphans)[:50]:
                    info = self.classes[orphan]
                    f.write(f"  {orphan}")
                    if info['extends']:
                        f.write(f" -> extends {info['extends']}")
                    f.write("\n")
                if len(orphans) > 50:
                    f.write(f"  ... and {len(orphans) - 50} more\n")
                    
            # Section 2: Package Organization
            f.write("\n\n" + "=" * 80 + "\n")
            f.write("2. PACKAGE ORGANIZATION\n")
            f.write("=" * 80 + "\n\n")
            
            packages = defaultdict(list)
            for class_name, info in self.classes.items():
                pkg = info['package'] or "(default)"
                packages[pkg].append(class_name)
                
            for pkg in sorted(packages.keys()):
                classes = packages[pkg]
                f.write(f"\nPackage: {pkg}\n")
                f.write(f"  Classes: {len(classes)}\n")
                if len(classes) <= 20:
                    for cls in sorted(classes):
                        f.write(f"    - {cls}\n")
                else:
                    for cls in sorted(classes)[:10]:
                        f.write(f"    - {cls}\n")
                    f.write(f"    ... and {len(classes) - 10} more\n")
                    
            # Section 3: Class References Network
            f.write("\n\n" + "=" * 80 + "\n")
            f.write("3. KEY CLASS REFERENCES\n")
            f.write("=" * 80 + "\n\n")
            
            # Find most referenced classes
            ref_count = defaultdict(int)
            for class_name, refs in self.class_references.items():
                for ref in refs:
                    ref_count[ref] += 1
                    
            top_referenced = sorted(ref_count.items(), key=lambda x: -x[1])[:30]
            
            f.write("Most Referenced Classes:\n")
            for i, (class_name, count) in enumerate(top_referenced, 1):
                f.write(f"  {i}. {class_name} ({count} references)\n")
                
            # Section 4: Important Looking Classes
            f.write("\n\n" + "=" * 80 + "\n")
            f.write("4. POTENTIALLY IMPORTANT CLASSES\n")
            f.write("=" * 80 + "\n\n")
            
            # Look for classes that might be important based on patterns
            important_patterns = [
                ('Game', 'Game-related classes'),
                ('Play', 'Gameplay classes'),
                ('Level', 'Level management'),
                ('Jelly', 'Jelly-specific classes'),
                ('Screen', 'Screen/UI classes'),
                ('State', 'State management'),
                ('Controller', 'Input/Control'),
                ('Manager', 'Manager classes'),
            ]
            
            f.write("Classes matching important patterns:\n\n")
            for pattern, description in important_patterns:
                matches = [c for c in self.classes.keys() if pattern.lower() in c.lower()]
                if matches:
                    f.write(f"{description}:\n")
                    for match in sorted(matches)[:10]:
                        info = self.classes[match]
                        f.write(f"  - {match}")
                        if info['extends']:
                            f.write(f" (extends {info['extends'].split(':')[-1]})")
                        f.write(f"\n    File: {info['file']}\n")
                    if len(matches) > 10:
                        f.write(f"  ... and {len(matches) - 10} more\n")
                    f.write("\n")
                    
            # Section 5: Statistics
            f.write("\n\n" + "=" * 80 + "\n")
            f.write("5. STATISTICS\n")
            f.write("=" * 80 + "\n\n")
            
            f.write(f"Total Classes: {len(self.classes)}\n")
            f.write(f"Total Scripts: {len(self.scripts)}\n")
            f.write(f"Total Standalone Methods: {len(self.methods)}\n")
            f.write(f"Unique Packages: {len(packages)}\n")
            
            # Count by parent class
            f.write("\nClass Distribution by Parent:\n")
            parent_counts = [(parent, len(children)) for parent, children in self.class_hierarchy.items()]
            parent_counts.sort(key=lambda x: -x[1])
            for parent, count in parent_counts[:20]:
                f.write(f"  {parent}: {count} subclasses\n")
                
        print(f"\nMapping report saved to: {output_file}")
        
    def _collect_descendants(self, class_name, collected):
        """Recursively collect all descendants of a class."""
        if class_name in self.class_hierarchy:
            for child in self.class_hierarchy[class_name]:
                if child not in collected:
                    collected.add(child)
                    self._collect_descendants(child, collected)


def main():
    source_dir = "/workspace/JellyGo-Source"
    
    analyzer = ASASMAnalyzer(source_dir)
    analyzer.analyze_all()
    analyzer.generate_mapping_report("/workspace/class_mappings.txt")
    
    print("\nDone! Check /workspace/class_mappings.txt for the full report.")


if __name__ == "__main__":
    main()
