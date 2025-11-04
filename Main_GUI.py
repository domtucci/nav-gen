from distutils.command.build import build
#import PySimpleGUI as sg
import pandas as pd
import os
import datetime as dt
from enum import Enum
import logging
import re
import op_parser as op
import sys
import yaml
import json
import argparse
from pathlib import Path

# Custom imports for linkage
import nav_gen_gui__3_ as NAV_GEN
import NAV_GEN_ADDITION_W as special_condition_gen
import add_zero_condition as zero_condition_gen


# here is where we are doing the json to conversion
def yaml_to_json(yaml_file, json_file):
    with open(yaml_file, 'r') as yaml_content:
        # Load the YAML
        yaml_data = yaml.safe_load(yaml_content)
    with open(json_file, 'w') as json_content:
        # dump YAML to JSON
        json.dump(yaml_data, json_content, indent=2)

# here is where we are doing a conversion
def json_to_yaml(json_file, yaml_file):
    with open(json_file, 'r') as json_content:
        # Load the JSON
        json_data = json.load(json_content)
    with open(yaml_file, 'w') as yaml_content:
        # dump JSON to YAML
        yaml.dump(json_data, yaml_content,default_flow_style=False, sort_keys=False, indent=2)



def main():
    # Add theme to window
    parser = argparse.ArgumentParser(description="Choose between GUI and command line")
    #parser.add_argument("-v", "--pysimple", action="store_true", help="Use the GUI if you have PySimpleGUI")
    #parser.add_argument("-c", "--command", type=str, help="Specify the JSON file path for command line mode")

    # File input
    parser.add_argument("-f", "--file", type=str, help="Path to the CSV wireframe file")

    # Selection of generation type
    parser.add_argument("-t", "--type", type=str, choices=['nav_interp', 'nav', 'interp'],
                        help="Specify the generation type: 'nav_interp', 'nav', or 'interp'")

    # Common arguments
    parser.add_argument("--name", type=str, help="Enter the name of the tree")
    parser.add_argument("--branch", type=str, help="Specify the branch name if applicable")
    parser.add_argument("--nav_v", type=str, help="Specify the tree version")
    parser.add_argument("--interp_v", type=str, help="Specify the interpretation version")
    parser.add_argument("--context", type=str, help="Enter context variables (comma-separated)")

    # Versioning for Navigation/Interpretation files
    parser.add_argument("--schema", type=str, choices=['V1', 'V2', 'V3'],
                        help="Specify the navigation schema version (V1, V2, or V3)")


    args = parser.parse_args()

    # Read file path



    # if args.pysimple:
    #     sg.theme("DarkTeal2")

    #     # Create Layout for how window will look
    #     layout_main = [[sg.Text("Upload the CSV of the Wireframe: "), sg.Input(key="file_path"), sg.FileBrowse(key="file_path_browse")],
    #                     [sg.Text("Please select an action: "), sg.Listbox(values=['Nav & Interp Generation', 'Nav Generation Only', 'Interp Generation Only'], size=(30,1), key='generator_choice')],
    #                     [sg.T("")],
    #                     [sg.Button("Confirm Selection", bind_return_key=True), sg.Button("Cancel")]]



    #     layout_nav = [[sg.T("")], 
    #             [sg.Text("Please enter the name of this tree: "), sg.Input(key='tree_name')],
    #             [sg.Text("Please enter the tree version: "), sg.Input(key="tree_version")],
    #             [sg.Text("Please enter any context variables you would like; be sure to separate each of them by a comma: "), sg.Input(key="context_variables")],
    #             [sg.Text("Please choose which version of the Navigation file to generate: "), sg.Listbox(values=['V3 Schema', 'V2 Schema', 'V1 Schema'], size=(12,1), key="nav_version")],
    #             [sg.T("")],
    #             [sg.Button("Submit", bind_return_key=True), sg.Button('Cancel')]]

    #     layout_interp = [[sg.T("")],
    #                     [sg.Text("Please enter the name of this tree: "), sg.Input(key='tree_name')],
    #                     [sg.Text("Please enter the interpretation version: "), sg.Input(key='interp_version')],
    #                     [sg.T("")],
    #                     [sg.Button("Submit", bind_return_key=True), sg.Button('Cancel')]]

    #     layout_nav_interp = [[sg.T("")],
    #                             [sg.Text("Please enter the name of this tree: "), sg.Input(key='tree_name')],
    #                             [sg.Text("Please enter the tree version: "), sg.Input(key="tree_version")],
    #                             [sg.Text("Please enter the interpretation version: "), sg.Input(key='interp_version')],
    #                             [sg.Text("Please enter any context variables you would like; be sure to separate each of them by a comma: "), sg.Input(key="context_variables")],
    #                             [sg.Text('Please select which version of the navigation file you would like to generate: '), sg.Listbox(values=['V3 Schema', 'V2 Schema', 'V1 Schema'], size=(12,1),key='nav_version')],
    #                             [sg.T("")],
    #                             [sg.Button("Submit", bind_return_key=True), sg.Button('Cancel')]]


    #     window = sg.Window('Main Menu', layout_main, size=(800, 180))
        
    #     while True:
    #         event_main, values_main = window.Read()
    #         if event_main == sg.WIN_CLOSED or event_main == 'Cancel':
    #             break
    #         elif event_main == 'Confirm Selection':
    #             selection = values_main['generator_choice'][0]
    #             file_path = values_main['file_path']
    #             branches=Generator(file_path, run=False).get_branch_names(file_path)
    #             if selection == 'Nav & Interp Generation':
    #                 window.close()
    #                 layout_nav_interp.insert(\
    #                 7, [sg.Text('Please select which branch you would like to generate: '), \
    #                     sg.Listbox(values=branches, size=(25,1),key='tree_branch')]\
    #                         )

    #                 window_nav_interp = sg.Window('Generator Generator', layout_nav_interp, size=(1050, 380))

    #                 while True:
    #                     event_nav_interp, values_nav_interp = window_nav_interp.Read()
    #                     if event_nav_interp == sg.WIN_CLOSED or event_nav_interp == 'Cancel':
    #                         break
    #                     elif event_nav_interp == 'Submit':
    #                         tree_name = values_nav_interp['tree_name']
    #                         tree_version = values_nav_interp['tree_version']
    #                         interp_version = values_nav_interp['interp_version']
    #                         context_variables = values_nav_interp['context_variables']
    #                         branch=values_nav_interp['tree_branch'][0]
    #                         if values_nav_interp['nav_version'][0] == 'V1 Schema':
    #                             v2_schema = False
    #                             v3_schema = False
    #                         elif values_nav_interp['nav_version'][0] == 'V2 Schema':
    #                             v2_schema = True
    #                             v3_schema = False
    #                         else:
    #                             v2_schema = False
    #                             v3_schema = True
    #                         window_nav_interp.close()
                
    #             elif selection == 'Nav Generation Only':
    #                 window.close()
    #                 layout_nav.insert(\
    #                 5, [sg.Text('Please select which branch you would like to generate: '), \
    #                     sg.Listbox(values=branches, size=(25,1),key='tree_branch')]\
    #                         )

    #                 window_nav = sg.Window('Navigation Generator', layout_nav, size=(1050, 300))

    #                 while True:
    #                     event_nav, values_nav = window_nav.Read()
    #                     if event_nav == sg.WIN_CLOSED or event_nav == 'Cancel':
    #                         break
    #                     elif event_nav == 'Submit':
    #                         tree_name = values_nav['tree_name']
    #                         tree_version = values_nav['tree_version']
    #                         context_variables = values_nav['context_variables']
    #                         branch=values_nav['tree_branch'][0]
    #                         if values_nav_interp['nav_version'][0] == 'V1 Schema':
    #                             v2_schema = False
    #                             v3_schema = False
    #                         elif values_nav_interp['nav_version'][0] == 'V2 Schema':
    #                             v2_schema = True
    #                             v3_schema = False
    #                         else:
    #                             v2_schema = False
    #                             v3_schema = True
    #                         window_nav.close()

    #             elif selection == 'Interp Generation Only':
    #                 window.close()

    #                 window_interp = sg.Window('Interpretation Generator', layout_interp, size=(650, 200))

    #                 while True:
    #                     event_interp, values_interp = window_interp.Read()
    #                     if event_interp == sg.WIN_CLOSED or event_interp == 'Cancel':
    #                         break
    #                     elif event_interp == 'Submit':
    #                         tree_name = values_interp['tree_name']
    #                         interp_version = values_interp['interp_version']
    #                         branch=''
    #                         v2_schema = None
    #                         window_interp.close()

    #     if selection == 'Nav & Interp Generation' and v2_schema == False and v3_schema == False:
    #         tree = Generator(path=file_path,
    #                     treename=tree_name,
    #                     treeversion=tree_version,
    #                     contextvariables=context_variables,
    #                     interpversion=interp_version,
    #                     type_id=Gen_type.NAV_INTERP_V1_SCHEMA,
    #                     branch_name=branch)
    #     elif selection == 'Nav & Interp Generation' and v2_schema == True:
    #         tree = Generator(path=file_path,
    #                     treename=tree_name,
    #                     treeversion=tree_version,
    #                     contextvariables=context_variables,
    #                     interpversion=interp_version,
    #                     type_id=Gen_type.NAV_INTERP_V2_SCHEMA,
    #                     branch_name=branch)
    #     elif selection == 'Nav & Interp Generation' and v3_schema == True:
    #         tree = Generator(path=file_path,
    #                     treename=tree_name,
    #                     treeversion=tree_version,
    #                     contextvariables=context_variables,
    #                     interpversion=interp_version,
    #                     type_id=Gen_type.NAV_INTERP_V3_SCHEMA,
    #                     branch_name=branch)
    #     elif selection == 'Nav Generation Only' and v2_schema == False and v3_schema == False:
    #         tree = Generator(path=file_path,
    #                     treename=tree_name,
    #                     treeversion=tree_version,
    #                     contextvariables=context_variables,
    #                     interpversion='',
    #                     type_id=Gen_type.NAV_V1_SCHEMA,
    #                     branch_name=branch)
    #     elif selection == 'Nav Generation Only' and v2_schema == True:
    #         tree = Generator(path=file_path,
    #                     treename=tree_name,
    #                     treeversion=tree_version,
    #                     contextvariables=context_variables,
    #                     interpversion='',
    #                     type_id=Gen_type.NAV_V2_SCHEMA,
    #                     branch_name=branch)
    #     elif selection == 'Nav & Interp Generation' and v3_schema == True:
    #         tree = Generator(path=file_path,
    #                     treename=tree_name,
    #                     treeversion=tree_version,
    #                     contextvariables=context_variables,
    #                     interpversion='',
    #                     type_id=Gen_type.NAV_INTERP_V3_SCHEMA,
    #                     branch_name=branch)
    #     elif selection == 'Interp Generation Only':
    #         tree = Generator(path=file_path,
    #                     treename=tree_name,
    #                     treeversion='',
    #                     contextvariables='',
    #                     interpversion=interp_version,
    #                     type_id=Gen_type.INTERP,
    #                     branch_name=branch)

    if args.file:
        
        file_path = Path(args.file)

        # Extract additional arguments
        tree_name = args.name
        tree_version = args.nav_v if args.nav_v else "1.0.0"  # Default version if not provided
        interp_version = args.interp_v if args.interp_v else "1.0.0"  # Default version if not provided
        context_variables = args.context if args.context else "area"
        branch = args.branch if args.branch else "all branches"

        # Determine schema selection
        v1_schema = args.schema == "V1"
        v2_schema = args.schema == "V2"
        v3_schema = args.schema == "V3"
        Both = args.type == "nav_interp"
        Nav_Only = args.type == "nav"
        Interp_Only = args.type == "interp"

        # Determine type ID for Generator

        if Both and v1_schema:
            tree = NAV_GEN.Generator(path=file_path,
                        treename=tree_name,
                        treeversion=tree_version,
                        contextvariables=context_variables,
                        interpversion=interp_version,
                        type_id=NAV_GEN.Gen_type.NAV_INTERP_V1_SCHEMA,
                        branch_name=branch)
        elif Both and v2_schema:
            tree = NAV_GEN.Generator(path=file_path,
                        treename=tree_name,
                        treeversion=tree_version,
                        contextvariables=context_variables,
                        interpversion=interp_version,
                        type_id=NAV_GEN.Gen_type.NAV_INTERP_V2_SCHEMA,
                        branch_name=branch)
        elif Both and v3_schema:
            tree = NAV_GEN.Generator(path=file_path,
                        treename=tree_name,
                        treeversion=tree_version,
                        contextvariables=context_variables,
                        interpversion=interp_version,
                        type_id=NAV_GEN.Gen_type.NAV_INTERP_V3_SCHEMA,
                        branch_name=branch)
        elif Nav_Only and v1_schema:
            tree = NAV_GEN.Generator(path=file_path,
                        treename=tree_name,
                        treeversion=tree_version,
                        contextvariables=context_variables,
                        interpversion='',
                        type_id=NAV_GEN.Gen_type.NAV_V1_SCHEMA,
                        branch_name=branch)
        elif Nav_Only and v2_schema:
            tree = NAV_GEN.Generator(path=file_path,
                        treename=tree_name,
                        treeversion=tree_version,
                        contextvariables=context_variables,
                        interpversion='',
                        type_id=NAV_GEN.Gen_type.NAV_V2_SCHEMA,
                        branch_name=branch)
        elif Nav_Only and v3_schema:
            tree = NAV_GEN.Generator(path=file_path,
                        treename=tree_name,
                        treeversion=tree_version,
                        contextvariables=context_variables,
                        interpversion='',
                        type_id=NAV_GEN.Gen_type.NAV_INTERP_V3_SCHEMA,
                        branch_name=branch)
        elif Interp_Only:
            tree = NAV_GEN.Generator(path=file_path,
                        treename=tree_name,
                        treeversion='',
                        contextvariables='',
                        interpversion=interp_version,
                        type_id=NAV_GEN.Gen_type.INTERP,
                        branch_name=branch)
        
    # here we need to convert the YAML to JSON but first we need to navigate the new folder
    script_dir = os.path.dirname(os.path.realpath(__file__))
    generated_folder = next((folder for folder in os.listdir(script_dir) if folder.startswith('GENERATED_')), None)

    if generated_folder:
        base_dir = os.path.join(script_dir, generated_folder)

        yaml_file_path = next((file for file in os.listdir(base_dir) if file.endswith('_interp.yaml')), None)

        if yaml_file_path:
            json_file_path = os.path.splitext(yaml_file_path)[0] + '.json'

            #Convert YAML to JSON using the def above (Jesse spent way too long converting to json using yaml.dump SMH)
            yaml_to_json(os.path.join(base_dir, yaml_file_path), os.path.join(script_dir, json_file_path))
            print(f"Converted YAML to JSON. Output saved to: {json_file_path}")
        else:
            print(f"No Matching YAML file found in the {generated_folder} folder.")
    else:
        print("No folder starting with Generated_ found.")
    #######################################
    # Here is our zero condition generator#
    #######################################

    interp_data = json.load(open(json_file_path))
    new_json_file, dirname = zero_condition_gen.create_files(tree_name)
    new_outcome_data = zero_condition_gen.add_zero_condition(interp_data, tree_name, dirname)
    new_outcome_data_json = new_outcome_data.to_json(orient='records')
    interp_data['outcomes'] = json.loads(new_outcome_data_json)

    for p in range(0, len(interp_data['outcomes'])):
        outcome_clean = zero_condition_gen.cleanNullTerms(interp_data['outcomes'][p])
        interp_data['outcomes'][p] = outcome_clean

    interp_data_json = json.dumps(interp_data)

    with open(new_json_file, 'w') as f:
        f.write(interp_data_json)
    #######################################
    # Here is our zero condition generator#
    #######################################

    ###########################################
    # Here is our special conditions generator#
    ###########################################

    interp_file_path = new_json_file
    csv_file_path = file_path

    conditions = special_condition_gen.extract_conditions_from_csv(csv_file_path)
    print("Conditions map:", conditions)

    with open(interp_file_path, 'r') as jsonfile:
        data = json.load(jsonfile)

    updated_data = special_condition_gen.integrate_conditions_into_json(data, conditions)

    new_file_path = interp_file_path.replace('.json', '_updated.json')
    with open(new_file_path, 'w') as outfile:
        json.dump(updated_data, outfile, indent=4)

    print(f"Successfully added conditions to the JSON file! New file saved as {new_file_path}")
    #window.close() 
    ###########################################
    # Here is our special conditions generator#
    ###########################################

    #####################################
    # Here is our JSON to YAML generator#
    #####################################         
    script_dir = os.path.dirname(os.path.realpath(__file__))
    generated_folder = next((folder for folder in os.listdir(script_dir) if folder.startswith('ZEROCONDITION_')), None)

    if generated_folder:
        base_dir = os.path.join(script_dir, generated_folder)

        json_file_path = next((file for file in os.listdir(base_dir) if file.endswith('_NEW_updated.json')), None)

        if json_file_path:
            yaml_file_path = os.path.splitext(json_file_path)[0] + 'Final_Version.yaml'

            #Convert JSON to YAML using the def above (Jesse spent way too long converting to json using yaml.dump SMH)
            json_to_yaml(os.path.join(base_dir, json_file_path), os.path.join(script_dir, yaml_file_path))
            print(f"Converted JSON to YAML. Output saved to: {yaml_file_path}")
        else:
            print(f"No Matching JSON file found in the {generated_folder} folder.")
    else:
        print("No folder starting with ZEROCONDITION_ found.")  
    #####################################
    # Here is our JSON to YAML generator#
    #####################################  
if __name__=='__main__':
    main()