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


class Gen_type(Enum):
    NAV_INTERP_V1_SCHEMA=1
    NAV_INTERP_V2_SCHEMA=2
    NAV_INTERP_V3_SCHEMA=3
    NAV_V1_SCHEMA=4
    NAV_V2_SCHEMA=5
    NAV_V3_SCHEMA=6
    INTERP=7



class Generator:
    # Members:
    # Class node: stores node info from wireframe
    # func get_branch_names: returns dict of branch_names: starting_nodes
    # func run: driver function for entire program
    # func extract_lines_and_nodes: parse CSV for lines and nodes
    # func extract_units: parse CSV for CWI info, populate self.cwi dict
    # func reformat_attributes_and_conditions: reformat how attributes and conditions are represented in self.cwi's for ease of writing
    # func build_tree: build tree DS representation of wireframe
    # func compress_tree: traverses branches applying get_real_children, rewiring child references to skip decisions elements
    # func add_questions_for_gotos: traverses branches applying get_child_questions, to write decision texts next to child reference
    # func get_child_questions: for all a given nodes children:=[child_ref, decision_text], populate decision_text if empty
    # func get_real_children: for all a nodes children are decisions, extract text and goto question in grandchild, if terminator extract text
    # func stringify_chain: edit goto_chain string appropriately for YAML writing
    # func populate_goto_chains: for all branches apply populate_goto_chains_util
    # func populate_goto_chains_util: get node's goto_chains, and recursively apply populate_goto_chains_util to list of next_nodes (returned from get_chain)
    # func get_chain: for a given node, get goto chains and return node immediately after end of chain
    # func preorderTraversal: traverse a tree DS applying a function, returning node list in preorder
    # func preorderTraversalUtil: actual function that traverses tree recursively
    # func search: search tree and or nodes_dict for node
    # func preorderSearch: recursively traverse tree searching for node
    # func search_node_dict: search nodes dict for element
    # func print_tree: #driver for print_tree_util
    # func print_tree_util: print all unique tree nodes
    # func qnames_to_write: create list of unique nodes to write to avoid duplicate writing
    # func write_nav_v1: write navigation.yaml file applying write_node_v1 for each unique node
    # func write_node_v1: for a given node write appropriate yaml code in V1 schema
    # func write_nav_v2: write navigation.yaml file applying write_node_v2 for each unique node
    # func write_node_v2: for a given node write appropriate yaml code in V2 schema
    # func write_interp: write interpretation.yaml file
    # func create_files: create file structure for output with timestamp

    class node:
        def __init__(self, id, type, data):
            self.id=id
            self.data=data
            self.type=type
            self.children=[]
            self.goto_chain={} #list of [decision, chain_text]
            self.nodes_dict={}

        def as_list(self):
            return [self.id, self.type, self.data, self.children, self.goto_chain]
        def __str__(self):
            return f"Node(id={self.id}, type={self.type}, data={self.data}"
        
    def __init__(self, path, treename='', treeversion='', contextvariables='', interpversion='', type_id=Gen_type.NAV_INTERP_V1_SCHEMA, run=True, branch_name='All Branches'):
        tbl=pd.read_csv(path, index_col=0)
        if run:
            self.run(path, treename, treeversion, contextvariables, interpversion, type_id, branch_name.lower())
        
    def get_branch_names(self, path):
        self.wireframe, self.nodes_dict=self.build_tree(path)
        branch_names=['All Branches']
        self.bnames_dict={}
        for rt in self.wireframe:
            if rt.data[0].lower()=='root':
                branch_names.append('Main')
                self.bnames_dict['main']=rt
            else:
                branch_names.append(rt.data[0])
                self.bnames_dict[rt.data[0].lower()]=rt
        return branch_names


    def run(self, path, treename, treeversion, contextvariables, interpversion, type_id, branch_name):
        self.wireframe, self.nodes_dict=self.build_tree(path) # contains list of every root node per page (list of trees)
        self.compress_tree()
        self.add_questions_for_gotos()
        self.populate_goto_chains()
        
        self.nav_file_name, self.interp_file_name=self.create_files(treename)
        if type_id==Gen_type.NAV_INTERP_V1_SCHEMA:
            self.nav_file = open(self.nav_file_name, 'w+')
            self.interp_file = open(self.interp_file_name, 'w+')
            self.write_nav_v1(treename, treeversion, contextvariables, branch_name)
            self.write_interp(treename, interpversion)
            self.nav_file.close()
            self.interp_file.close()
        elif type_id==Gen_type.NAV_INTERP_V2_SCHEMA:
            self.nav_file = open(self.nav_file_name, 'w+')
            self.interp_file = open(self.interp_file_name, 'w+')
            self.write_nav_v2(treename, treeversion, contextvariables, branch_name)
            self.write_interp(treename, interpversion)
            self.nav_file.close()
            self.interp_file.close()
        elif type_id==Gen_type.NAV_INTERP_V3_SCHEMA:
            self.nav_file = open(self.nav_file_name, 'w+')
            self.interp_file = open(self.interp_file_name, 'w+')
            self.write_nav_v3(treename, treeversion, contextvariables, branch_name)
            self.write_interp(treename, interpversion)
            self.nav_file.close()
            self.interp_file.close()
        elif type_id==Gen_type.NAV_V1_SCHEMA:
            self.nav_file = open(self.nav_file_name, 'w+')
            self.write_nav_v1(treename, treeversion, contextvariables, branch_name)
            self.nav_file.close()
        elif type_id==Gen_type.NAV_V2_SCHEMA:
            self.nav_file = open(self.nav_file_name, 'w+')
            self.write_nav_v2(treename, treeversion, contextvariables, branch_name)
            self.nav_file.close()
        elif type_id==Gen_type.INTERP:
            self.interp_file = open(self.interp_file_name, 'w+')
            self.write_interp(treename, interpversion)
            self.interp_file.close()
            # easy_start=self.search(, 'choice_conduit_work')
        
        
        # for branch in self.wireframe:
        #     print('\n\n', branch.data[0])
        #     self.print_tree(branch_name)
        #self.print_tree(self.wireframe[0])
        #print(self.preorderTraversal(self.wireframe[0]))
        #print(self.search(self.wireframe[1], 'num_ft_awg_wire').as_list())
        
        self.elements=[]


    #input: table
    #output: lines:= {source: [dest, text]} and nodes:={node_id: [node_id, type, data, children]}
    def extract_lines_and_nodes(self, tbl): 
        lines={}
        nodes={}
        for i in range(1,len(tbl)+1): #loop through the rows and grab the lines
            type=tbl.loc[i,'Name']
            text=tbl.loc[i,'Text Area 1'] 
            
            split_str=str(text).replace('\u2028','\n') #replace funky line break with line break escape character
            split_str=split_str.split('\n') #split the question text by lines [q_name, q_text, q_type_or_choices]
            split_str=[e for e in split_str if e.strip()]#for each element of split_str, only keep elements if they're nonempty note: ' ' is considered empty (i.e. e.strip()==True)
            
            try:
                if 'choice' in split_str[0].lower():
                    for j in range(2, len(split_str)):
                        split_str[j]=split_str[j][2:]
                        split_str[j].strip()
            except:
                pass

                
            if type=="Line":

                if pd.isna(tbl.loc[i, 'Line Source']) or pd.isna(tbl.loc[i, 'Line Destination']):
                    print(f"Error in line {i}: 'Line Source' or 'Line Destination' is empty or null. Check the question node to find unconnected line")
                    continue
                
                node_text= '' if pd.isna(tbl.loc[i,'Text Area 1']) else str(tbl.loc[i,'Text Area 1'])
                try:
                    if int(tbl.loc[i,'Line Source']) not in lines.keys():
                        lines[int(tbl.loc[i,'Line Source'])]=[[int(tbl.loc[i,'Line Destination']), node_text]]
                    else:
                        lines[int(tbl.loc[i,'Line Source'])].append([int(tbl.loc[i,'Line Destination']), node_text])
                except:
                    pass#print(int(tbl.loc[i,'Line Source']))
            else: 
                nodes[i]=self.node(i,tbl.loc[i,'Name'],split_str)

        return lines, nodes

    
    def extract_units(self, tbl):
        doc_text = []
        self.cwis={}
        for i in range(1,len(tbl)+1): #loop through the rows and grab the lines
            type=tbl.loc[i,'Name']
            text=tbl.loc[i,'Text Area 1'] 
            
            split_str=str(text).replace('\u2028','\n') #replace funky line break with line break escape character
            
            #split_str=[e for e in text if e.strip()]#for each element of split_str, only keep elements if they're nonempty note: ' ' is considered empty (i.e. e.strip()==True)
            
            if type == 'Document' and 'CWI' in text:
                doc_text.append(split_str)


        delim='CWI:'
        for i,doc_str in enumerate(doc_text):
            str_cwi_list=[delim+unit_info for unit_info in doc_str.split('CWI:') if unit_info]
            for j, unit_str in enumerate(str_cwi_list):
                unit_str=unit_str.replace('|\n','')
                unit_str_list=unit_str.split('\n')
                while '' in unit_str_list:
                    unit_str_list.remove('')
                str_cwi_list[j]=unit_str_list

                unit_name=unit_str_list[0].replace(' ','').split(':')[1]
                if unit_name not in self.cwis:
                    self.cwis[unit_name]=[]
                self.cwis[unit_name].append(unit_str_list[1:])

        for unit in self.cwis:
            definitions=[]
            for definition in self.cwis[unit]:
                defn=[]
                for  expression in definition:
                    if expression.isspace() or expression.strip()=='':
                        continue
                    else:
                        defn.append(expression)
                definitions.append(defn)
            self.cwis[unit]=definitions
         
        #print(self.cwis)

    def reformat_attributes_and_conditions(self):
        
        for unit in self.cwis:
            definitions=[]
            for definition in self.cwis[unit]:
                new_definition=[]
                attributes={}
                conditions={}
                for expression in definition:
                    if expression.isspace() or expression.strip()=='':
                        continue
                    if ':' in expression and 'INDEX-' not in expression and 'loop_index' not in expression:
                        split_exp=expression.split(':')
                        if op.is_operation(split_exp[1]) and ('true' and 'false' not in split_exp[1]):
                            attributes[split_exp[0]]=op.expression_to_prefix(split_exp[1])
                        else:
                            attributes[split_exp[0]]=split_exp[1].strip()
                        #print(expression)
                        #print(split_exp)
                    elif '==' in expression and 'INDEX-' not in expression and 'loop_index' not in expression and '"' not in expression:
                        split_exp=expression.split('==')
                        if op.is_operation(split_exp[1]):
                            conditions[split_exp[0]]=['==',split_exp[0]]+op.expression_to_prefix(split_exp[1])
                        else:
                            conditions[split_exp[0]]=split_exp[1].replace("'","").strip()
                    elif op.is_comparison(expression) and "loop_index" not in expression:
                        #print('Is this what I am looking for:', expression)
                        #delimited_exp = op.add_delim(op.logical_ops, expression, '|')
                        split_exp = expression.split(' ')
                        #print(split_exp)

                        # Create a new condition entry
                        new_condition = [split_exp[1], split_exp[0]] + op.expression_to_prefix(split_exp[2:])

                        # Check if the key already exists in the conditions dictionary
                        if split_exp[0] in conditions:
                            conditions[split_exp[0]].extend(new_condition)
                        else:
                            conditions[split_exp[0]] = new_condition

                        #print(conditions)
                    else:
                        # print(f'ERR: {unit}: could not interpret {expression}')
                        if 'loop_index' not in expression and '"' not in expression and 'INDEX-' not in expression:
                            logging.error(f'ERR: {unit}: could not interpret {expression}')
                new_definition.append(attributes)
                new_definition.append(conditions)
                definitions.append(new_definition)
            self.cwis[unit]=definitions
        
        # for unit in self.cwis:
        #     print(unit,':',self.cwis[unit],'\n')

    #the goal of this function is to build a tree data structure as a 1-1 representation of the wireframe
    #input: path to csv
    #output: a reference to the root of the tree
    #note: after this function every node with node_id in lines.keys() should have children nodes
    def build_tree(self, path): 
        tbl=pd.read_csv(path, index_col=0) 
        lines, nodes= self.extract_lines_and_nodes(tbl)
        self.extract_units(tbl)
        self.reformat_attributes_and_conditions()
        for src_id in lines.keys():
            for dest_text in lines[src_id]: 
                dest_id=dest_text[0]
                try:
                    #print(f"src_id: {src_id}")
                    #print(f"dest_id: {dest_id}")
                    #print(f"Nodes keys: {nodes.keys()}")

                    nodes[src_id].children.append([nodes[dest_id], dest_text[1]])
                except KeyError as e:
                    if e.args[0] == dest_id:
                        error_message = (
                            f"!!! Missing Destination Node ERROR !!!\n"
                            f"KeyError: Node ID {dest_id} (from dest_id) not found in 'nodes' dictionary.\n"
                            f"Problematic Source Node ID: {src_id}\n"
                            f"Derived src_id: {src_id}\n"
                            f"Derived dest_id: {dest_id}\n"
                            f"ACTION REQUIRED: Check your CSV file for rows where destination ID is '{dest_id}' "
                            f"or source ID is '{src_id}'. The node with ID {dest_id} needs to be defined "
                            f"earlier in the CSV or its reference corrected."
                        )
                        logging.error(error_message)
                        # You might also want to:
                        # 1. Store these errors in a list within your Generator class
                        #    self.errors.append({"type": "MissingNode", "dest_id": dest_id, "src_id": src_id})
                        # 2. Or, if this is a critical error, you might still want to
                        #    raise a custom exception after logging it, to stop execution.
                        #    raise YourCustomTreeBuildingError(error_message)
                    else:
                        raise e # Re-raise if it's not the specific KeyError we're handling

        #print(lines)
        tree_list = []
        try:
            for node in nodes.values(): 
                if node.type.lower()=='manual input' or node.data[0].lower()=='root':
                    tree_list.append(node)
            return tree_list, nodes
        except:
            logging.error('build_tree(): Unable to find root node. Ensure that root question is defined with a manual input.')
            # for node in nodes.values(): 
            #     if node.type.lower()=='process':
            #         return node
    
    def compress_tree(self):
        for branch in self.wireframe: #traverse each branch and reconfigure tree connections to extract decision text and skip decisions
            self.preorderTraversal(branch, self.get_real_children)

    def add_questions_for_gotos(self):
        for branch in self.wireframe: #traverse each branch and reconfigure tree connections to extract decision text and skip decisions
            self.preorderTraversal(branch, self.get_child_questions)

    def get_child_questions(self, node, *args):
        for child in node.children:
            if child[1]=='':
                child[1]=child[0].data[0]

    def get_real_children(self, node, *args): #if nodes children are decisions, extract text and goto question in grandchild, if terminator extract text
        new_children=[]
        if node.type.lower() == 'process' or node.type.lower() == 'preparation': #decisions should only come from process elements
            for child in node.children: #loop through children
            #check for line connection errors
                if child[0].type.lower() == 'decision': #if child is a decision, make roots child it's grandchild, skipping the decision
                    if not child[0].children or not child[0].children[0]:
                        print(f"Unexpected data structure for decision: {child[0]}")
                        continue  # Skip this child and move to the next one

                    decision_text= child[0].data[0]
                    #print(node.children)
                    grandchild=child[0].children[0][0]
                    new_children.append([grandchild, decision_text])
                elif child[0].type.lower() in ['terminatorblock', 'terminator']: #if child is a decision, make roots child it's grandchild, skipping the decision                 
                    new_children.append([child[0], child[0].type])
                else: #if the child is not a decision, maybe because decision text is already there from line extraction
                    new_children.append(child) #make the child the same
        else: #if the current node isn't a process, the children shouldn't change
            new_children=node.children  
        
        node.children=new_children #set child to new_children   

        return node

    
    def stringify_chain(self, chain):
        chain_str=''
        if len(chain)>1:
            chain_str='['
            for q_name in chain[:-1]:
                chain_str+=q_name
                chain_str+=', '
            chain_str+=chain[-1]+']'
        elif len(chain)==1:
            chain_str=chain[0]
        return chain_str

    # def remove_duplicate_chains(self, root):
    #     root.goto_chain=[x for x in root.goto_chain if x not in root.goto_chain]

    def populate_goto_chains(self):
        for branch in self.wireframe:
            self.populate_goto_chains_util(branch.children[0][0])

    def populate_goto_chains_util(self, root, next_nodes=[]):
        try:
            if root:
                for child in root.children:
                    #print('pgc-CHILD:[',child[0].data[0], child[1],']')
                    chain=[]
                    next_node=self.get_chain(child[0], chain)
                    #print('pgc-NEXT:', next_node)
                    next_nodes.append(next_node)
                    chain_str=self.stringify_chain(chain)
                    if child[1] not in root.goto_chain.keys():
                        root.goto_chain[child[1]]=chain_str
                #time.sleep(1)
                next_nodes= list(filter(None, next_nodes)) #get rid of all none values from traversing children
            else:
                return
        
            #print('\npgc-POST ROOT:',root.goto_chain)
            #print('pgc-NEXT ROOT:',[x.data[0] for x in next_nodes])
            if len(next_nodes)>0:
                self.populate_goto_chains_util(next_nodes.pop(0),next_nodes)
        except Exception as e:
            print(f"Error occured at line Node(id={root.id}, type={root.type}, data={root.data}: {e}")
            print('pgc-CHILD:[',child[0].data[0], child[1],']')

        
    def get_chain(self, root, chain, in_loop=False):
        #print('gc-ROOT:',root.as_list())
        if not root.children:
            return root
        if len(root.children)>1: #if a diverging choice return node where choice diverges as end of path
            chain.append(root.data[0])
            if not in_loop:
                return root
            else: 
                endloop_next=None
                r_val=None
                for c in root.children:
                    root.goto_chain[c[1]]=[]
                    r_val=self.get_chain(c[0], root.goto_chain[c[1]],True) #recursively populate child goto_chains until you reach the end loop
                    if len(root.goto_chain[c[1]])==1: #bc we initialized as list, revert to str if only 1 element
                        root.goto_chain[c[1]]=root.goto_chain[c[1]][0]
                    #print(root.data[0],'loopchild:',c[1], root.goto_chain[c[1]], 'rval:', r_val.data[0])
                return r_val #if wireframe is correct, r_val should always come from end loop conditions          
        # elif (root.type.lower()=='preparation' and root.data[0].lower()!='end form'):
        #     print('Does this work in anyway?')  
        #     chain.append(root.data[0])
        #     if not in_loop:
        #         return root
        #     else: 
        #         endloop_next=None
        #         r_val=None
        #         for c in root.children:
        #             root.goto_chain[c[1]]=[]
        #             r_val=self.get_chain(c[0], root.goto_chain[c[1]],True) #recursively populate child goto_chains until you reach the end loop
        #             if len(root.goto_chain[c[1]])==1: #bc we initialized as list, revert to str if only 1 element
        #                 root.goto_chain[c[1]]=root.goto_chain[c[1]][0]
        #             #print(root.data[0],'loopchild:',c[1], root.goto_chain[c[1]], 'rval:', r_val.data[0])
        #         return r_val #if wireframe is correct, r_val should always come from end loop conditions

        elif (root.type.lower()=='predefined process' and root.data[0].lower()!='end loop'): #if its a loop, seek for endloop and return chain after end loop
            #print('gc-loop_div',chain)
            chain.append(root.data[0])
            
            loop_chain=[]
            after_loop=self.get_chain(root.children[0][0], loop_chain, True)
            #print(loop_chain, 'AFTER LOOP:', after_loop.data[0])
            chain_str=self.stringify_chain(loop_chain)
            root.goto_chain['loop']=chain_str
            after_loop =self.get_chain(after_loop, chain, in_loop)
            #if after_loop:
                #print(root.data[0], after_loop.as_list())
            return after_loop #fill loop goto_chain
        elif (root.type.lower()=='predefined process' and root.data[0].lower()=='end loop'): #if endloop
           in_loop=False
           #print('children',root.data,root.children)
           return root.children[0][0]  #return end loop node that should only happen when in_loop
        elif root.type.lower()=="terminatorblock":
            #print('gc-term',chain)
            return
        elif root.type.lower()=="terminator":
            #print('gc-term',chain)
            return
        elif  (len(root.children)==1 and root.children[0][0].type.lower()=="terminatorblock" or root.children[0][0].type.lower()=="terminator") and not in_loop:
            chain.append(root.data[0])
            return
        else: #case where only 1 child and the child doesn't diverge
            chain.append(root.data[0])
          #  print('gc-goto',chain)
            return self.get_chain(root.children[0][0], chain, in_loop)
    
    def preorderTraversal(self,root, func = None, *args):
        answer = []
        self.preorderTraversalUtil(root, answer, func, args)
        return answer

    def preorderTraversalUtil(self,root, answer, func = None, *args):
        if func:    
            if root is None:
                return
            func(root, args)    
            answer.append(root.data[0])
            for child in root.children:
                self.preorderTraversalUtil(child[0], answer, func)
            return root
        else:
            if root is None:
                return
            answer.append(root.data[0])
            for child in root.children:
                self.preorderTraversalUtil(child[0], answer, func)
            return root

    def search(self,target, root= None, type=None, dict_first=False):
        if not dict_first:
            ans=self.preorderSearch(root, target, type)
            if ans:
                return ans
            else:
                print('Searching for isolated path...')
                return self.search_node_dict(target, type)
        else:
            return self.search_node_dict(target, type)
    def preorderSearch(self,root, target, type=None):
        #print(root.data[0])
        # if root is None:
        #     return
        if type:
            if root.data[0].lower() == target.lower() and type.lower== root.type.lower():
                return root
            else:
                for child in root.children:
                    ans=self.preorderSearch(child[0], target)
                    if ans and ans.data[0].lower()== target.lower() and type.lower== ans.type.lower():
                        return ans
        else:
            if root.data[0].lower() == target.lower():
                return root
            else:
                for child in root.children:
                    ans=self.preorderSearch(child[0], target)
                    if ans and ans.data[0].lower()== target.lower():
                        return ans

    def search_node_dict(self, target, type=None):
        if isinstance(type, list):
            for i in range(len(type)):
                type[i]=type[i].lower()


        if isinstance(type, str):
            for key in self.nodes_dict.keys():
                if self.nodes_dict[key].data[0].lower() == target.lower() and self.nodes_dict[key].type.lower()==type.lower():
                    return self.nodes_dict[key]
        elif isinstance(type, list):
            for key in self.nodes_dict.keys():
                if self.nodes_dict[key].data[0].lower() == target.lower() and self.nodes_dict[key].type.lower() in type:
                    return self.nodes_dict[key]
        else:
            for key in self.nodes_dict.keys():
                if self.nodes_dict[key].data[0].lower() == target.lower():
                    return self.nodes_dict[key]
        return None

    def print_tree(self, root):
        tree_nodes=[]
        self.print_tree_util(root, tree_nodes)
        tree_nodes=list(set(tree_nodes))
        for node in tree_nodes:
            print(node.as_list(),'\n')
    
    def print_tree_util(self, root, nodes):
        if len(root.children)==0:
            return
        else:
            nodes.append(root)
            for child in root.children:
                self.print_tree_util(child[0], nodes)
  
    def qnames_to_write(self, branch_name):
        nodes_q = []
        if branch_name=='all branches':
            for branch in self.wireframe: #append list of questions in each branch 
                nodes_q += self.preorderTraversal(branch.children[0][0])
        else:
            nodes_q += self.preorderTraversal(self.bnames_dict[branch_name].children[0][0])
        
        # for key in self.nodes_dict:
            
        #     if (self.nodes_dict[key].type.lower()=='process' or self.nodes_dict[key].type.lower()=='predefined process') and\
        #         (self.nodes_dict[key].data[0].lower() not in nodes_q) and\
        #         branch_name=='all branches':
                
        #         nodes_q.append(self.nodes_dict[key].data[0])
        #     elif (self.nodes_dict[key].type.lower()=='process' or self.nodes_dict[key].type.lower()=='predefined process') and\
        #         (self.nodes_dict[key].data[0].lower() not in nodes_q):
                
        #         nodes_q.append(self.nodes_dict[key].data[0])
        #     elif self.nodes_dict[key].type.lower()=='connector' and self.nodes_dict[key].data[0].lower() not in nodes_q:
        #         qname= self.nodes_dict[key].data[0]
        #         nodes_q.append(qname)
           

        nodes_q = list(set(nodes_q))
        
        try:
            nodes_q.remove('end form')
        except ValueError:
            pass
        try:
            nodes_q.remove('end loop')
        except ValueError:
            pass
        try:
            nodes_q.remove('End Loop')
        except ValueError:
            pass
        try:
            nodes_q.remove('End loop')
        except ValueError:
            pass
        try:
            nodes_q.remove('end Loop')
        except ValueError:
            pass
        try:
            nodes_q.remove('Terminator')
        except ValueError:
            pass
        try:
            nodes_q.remove('terminator')
        except ValueError:
            pass

        #print(nodes_q)
        self.to_write=nodes_q
        
    def write_nav_v1(self, treename, treeversion, contextvariables, branch_name):
        tree_name=treename
        tree_version=treeversion
        root_question=self.wireframe[0].children[0][0].data[0]
        context_variables=contextvariables
        yaml_str = 'metadata:\n  tree_name: '+tree_name+'\n  tree_version: '+tree_version+'\n  schemaVersion: "1.0.0"\n  root: '+root_question+'\n  context: '+context_variables+'\n\nquestions:'
        self.nav_file.write(yaml_str) 
        yaml_str=''
        self.qnames_to_write(branch_name=branch_name)
        #print(self.to_write)
        if branch_name=='all branches': #write during preordertraversal
            for branch in self.wireframe:
                self.preorderTraversal(branch.children[0][0], self.write_node_v1)
        else:
            self.preorderTraversal(self.bnames_dict[branch_name].children[0][0], self.write_node_v1)
            
        if len(self.to_write)>0: #if some questions were missed on traversal, search dictionary
            #print('\n',self.to_write,'\n')
            for qname in self.to_write:
                # try:
                node=self.search(target=qname, dict_first=True)
                #print(node.data)
                self.write_node_v1(node)
                # except:
                #     print('failed to write ', qname)

    def write_node_v1(self, node, *args):
        #print(len(self.to_write), node.data[0])
        if node.data[0] not in self.to_write:
            #print(node.data[0])
            return
        yaml_str = ""
        if node.type.lower() == "process":
            if "choice_" in node.data[0].lower():    
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"type: choices\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"choices:\n"
                    yaml_str += "      "+"source: list\n"
                    yaml_str += "      "+"list:\n"
                    self.to_write.remove(node.data[0])
                    if len(node.goto_chain.keys())==0:
                        #print(node.data[0], len(node.goto_chain.keys()), node.data[2:])
                        for ans in node.data[2:]:
                            if ans.lower()=='yes' or ans.lower()=='no':
                                yaml_str += "        - '"+ans+"'\n"
                            else:
                                yaml_str += "        - "+ans+"\n"
                    elif len(node.goto_chain.keys())==1:
                        #print(node.data[0], len(node.goto_chain.keys()), node.data[2:])
                        for ans in node.data[2:]:
                            if ans.lower()=='yes' or ans.lower()=='no':
                                yaml_str += "        - '"+ans+"'\n"
                            else:
                                yaml_str += "        - "+ans+"\n"
                        if 'End Loop' not in node.goto_chain and 'Terminator' not in node.goto_chain:
                            yaml_str += "    "+"goto: "+str(list(node.goto_chain.values())[0])+'\n\n'
                    elif len(node.goto_chain.keys())>1:
                        
                        #print(node.data[0], len(node.goto_chain.keys()), node.data[2:], node.goto_chain,'\n')
                        for ans in node.data[2:]:
                            if ans.lower()=='yes' or ans.lower()=='no':
                                yaml_str += "        - '"+ans+"'"
                            else:
                                yaml_str += "        - "+ans

                            if ans in node.goto_chain.keys() and node.goto_chain[ans] not in ['',[]]:
                                yaml_str +=':\n'
                                yaml_str += "            goto: "+str(node.goto_chain[ans])+'\n'
                            else:
                                yaml_str +='\n'
                        
                                 
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
        
            elif "num_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"type: input\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"input:\n"
                    yaml_str += "      "+"source: decimal\n"
                    yaml_str += "      "+"validation:\n"
                    yaml_str += "        "+"type: regex\n"
                    yaml_str += "        "+'value: "^\\\d+\\\.?\\\d*$"'+'\n'
                    self.to_write.remove(node.data[0])
                    if len(node.goto_chain.keys())==1 and ('End Loop' not in node.goto_chain and 'Terminator' not in node.goto_chain):

                        yaml_str += "    "+"goto: "+str(list(node.goto_chain.values())[0])+'\n\n'
                    
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "text_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"type: input\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"input:\n"
                    yaml_str += "      "+"source: text\n"
                    yaml_str += "      "+"validation:\n"
                    yaml_str += "        "+"type: regex\n"
                    yaml_str += "        "+'value: "^(\\\S|\\\s){1,200}$"'+'\n'
                    self.to_write.remove(node.data[0])
                    if len(node.goto_chain.keys())==1 and ('End Loop' not in node.goto_chain and 'Terminator' not in node.goto_chain):
                        yaml_str += "    "+"goto: "+str(list(node.goto_chain.values())[0])+'\n\n'
                    
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "pic_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"type: photo\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"photo:\n"
                    yaml_str += "      "+"validation:\n"
                    yaml_str += "        "+"type: regex\n"
                    yaml_str += "        "+'value: ".*"'+'\n'
                    self.to_write.remove(node.data[0])
                    if len(node.goto_chain.keys())==1 and ('End Loop' not in node.goto_chain and 'Terminator' not in node.goto_chain):
                        yaml_str += "    "+"goto: "+str(list(node.goto_chain.values())[0])+'\n\n'
                    
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "swipe_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"type: swipe\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    self.to_write.remove(node.data[0])
                    if len(node.goto_chain.keys())==1 and ('End Loop' not in node.goto_chain and 'Terminator' not in node.goto_chain):
                        yaml_str += "    "+"goto: "+str(list(node.goto_chain.values())[0])+'\n\n'
                    
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "range_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"type: input\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"input:\n"
                    yaml_str += "      "+"source: Range\n"
                    yaml_str += "      "+"validation:\n"
                    yaml_str += "        "+"type: regex\n"
                    yaml_str += "        "+'value: ".*"'+'\n'
                    self.to_write.remove(node.data[0])
                    if len(node.goto_chain.keys())==1 and ('End Loop' not in node.goto_chain and 'Terminator' not in node.goto_chain):
                        yaml_str += "    "+"goto: "+str(list(node.goto_chain.values())[0])+'\n\n'
                    
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "qr_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"type: qr\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"qr:\n"
                    yaml_str += "      "+"validation:\n"
                    yaml_str += "        "+"type: regex\n"
                    yaml_str += "        "+'value: ".*"'+'\n'
                    self.to_write.remove(node.data[0])
                    if len(node.goto_chain.keys())==1 and ('End Loop' not in node.goto_chain and 'Terminator' not in node.goto_chain):
                        yaml_str += "    "+"goto: "+str(list(node.goto_chain.values())[0])+'\n\n'
                    
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
        elif node.type.lower() == "predefined process" and (node.data[0].lower()!='end loop' or node.data[0].lower()!='looping question'):
            try: 
                yaml_str += "\n  "+node.data[0]+":\n"
                yaml_str += "    "+"type: input\n"
                yaml_str += "    "+"text: "+node.data[1]+"\n"
                yaml_str += "    "+"input:\n"
                yaml_str += "      "+"source: number\n"
                yaml_str += "      "+"validation:\n"
                yaml_str += "        "+"type: regex\n"
                yaml_str += "        "+'value: "^\\\\d+$"'+'\n'
                self.to_write.remove(node.data[0])
                if len(node.goto_chain.keys())==1:
                    yaml_str += "    "+"loop: "+str(list(node.goto_chain.values())[0])+'\n\n'
            except:
                logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
        elif node.type.lower() == 'connector':
            qnode= self.search(node.data[0], dict_first=True, type=['process', 'predefined process'])
            self.populate_goto_chains_util(root=qnode)
            self.preorderTraversal(qnode,self.write_node_v1)
            #print(yaml_str)
        self.nav_file.write(yaml_str)
        return yaml_str

    
    def write_nav_v2(self, treename, treeversion, contextvariables, branch_name, left_margin=4):
        tree_name=treename
        tree_version=treeversion
        context_variables_list = str(contextvariables).split(",")
        context_variables_list = [x.strip() for x in context_variables_list]
        yaml_str = 'Id: null\napplication: rtn\nname: '+tree_name+'\nversion: '+tree_version+'\nschemaVersion: "2.0"\ndialogueSchemaVersion: "1.0"\ncontext:'
        for index in range(len(context_variables_list)):
            try:
                yaml_str += '\n  - '+context_variables_list[index]
            except:
                logging.error('COULD NOT WRITE CONTEXT VARIABLE "'+context_variables_list[index]+'" TO NAVIGATION FILE')
        root = self.wireframe[0].children[0][0].data[0]
        root_list = root.split(' ') #for the 'if statement'.
        if root_list[0] in op.context_variables:
            yaml_str+='\nroot:\n  conditionalGoto:\n'
            combine_roots = [self.wireframe[0].children[0][0].data[0], self.wireframe[1].children[0][0].data[0]]
            for i in combine_roots:
                root_condition = i.split(' ')
                yaml_str+=self.spaces(left_margin)+"- operation: '"+root_condition[1]+"'\n"
                yaml_str+=self.spaces(left_margin+2)+'args:\n'
                yaml_str+=self.spaces(left_margin+4)+'- context: '+root_condition[0]+'\n'
                yaml_str+=self.spaces(left_margin+4)+"- '"+root_condition[2]+"'\n"
                yaml_str+=self.spaces(left_margin+2)+'goto:\n'
                yaml_str+=self.spaces(left_margin+4)+"- "+root_condition[3]+"\n"
        else:
            yaml_str+='\nroot:\n  goto:\n    - '+root+''
        yaml_str+='\nquestions:'
        self.nav_file.write(yaml_str) 
        yaml_str=''
        self.qnames_to_write(branch_name=branch_name)
        #print(self.to_write)
        for branch in self.wireframe:
            self.preorderTraversal(branch.children[0][0], self.write_node_v2)
        
        if len(self.to_write)>0:
            #print('\n',self.to_write,'\n')
            for qname in self.to_write:
                # try:
                node=self.search(target=qname, dict_first=True)
                self.write_node_v2(node)
                # except:
                #     print('failed to write ', qname)

    def write_node_v2(self, node, *args):
        #print(f"Entering write_node_v2 with node: {node}")
        written_answers = []
        #print("Node type:", node.type.lower())
        #print("Node data:", node.data)
        #print("Node children:", node.children)
        #print("Node chain:", node.goto_chain)
        # here is where we need to stop the looping 
        if node.data[0] not in self.to_write:

            return
        # else:
        #     print("Current node:", node)
        yaml_str = ""
        if node.type.lower() == "process":
            #print("Processing Process node...")
            if "choice_" in node.data[0].lower():    
                try:
                    yaml_str += "\n  "+node.data[0]+":"
                    yaml_str += "\n    "+"text: "+node.data[1]
                    yaml_str += "\n    "+"type: choices"
                    yaml_str += "\n    "+"source:"
                    yaml_str += "\n      "+"type: list"
                    yaml_str += "\n      "+"list:"
                    node.data[2:] = [choice.strip() for choice in node.data[2:]]
                    for ans in node.data[2:]:
                        if ans.lower()=='yes' or ans.lower()=='no':
                            yaml_str += "\n        - '"+ans+"'"
                        else:
                            yaml_str += "\n        - "+ans
                    self.to_write.remove(node.data[0])
                    processed_keys = set()
                    if len(node.goto_chain.keys())==1:
                        print(node.data[0], len(node.goto_chain.keys()), node.data[2:])
                        if '' not in node.goto_chain.keys(): 
                            yaml_str += "\n    "+"goto:"
                            for ans in node.data[2:]:
                                gotos = node.goto_chain[ans].strip('][').split(", ")
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                        else:
                            yaml_str += "\n    "+"goto:"
                            gotos = list(node.goto_chain.values())[0]
                            gotos = gotos.strip('][').split(", ")
                            for i in range(len(gotos)):
                                yaml_str += "\n      - "+gotos[i]
                    elif len(node.goto_chain.keys())>1:
                        #print(node.data[2:],node.goto_chain,'\n')
                        # for ans in node.data[2:]:
                        #     if ans.lower()=='yes' or ans.lower()=='no':
                        #         yaml_str += "\n          - '"+ans+"'"
                        #     else:
                        #         yaml_str += "\n          - "+ans
                        yaml_str += '\n    conditionalGoto:'
                        for ans in node.data[2:]:
                            if ans == 'Production' or ans == 'Non Production' or ans == 'Non-Production':
                                if ans in node.goto_chain.keys() and node.goto_chain[ans]!='':
                                    yaml_str += "\n      - answers:\n          - '"+ans+"'\n        goto:"
                                    gotos = node.goto_chain[ans].strip('][').split(", ")
                                    for i in range(len(gotos)):
                                        yaml_str += "\n          - "+gotos[i]
                                else:
                                    continue
                            else:
                                for key in node.goto_chain.keys():   
                                    #print('goto chain key ', key, node.data[0], node.goto_chain)
                                    if key in processed_keys:
                                        continue 
                                    else:           
                                        if ans in key and node.goto_chain[key]!='' and ';' in key:
                                            if ans not in written_answers:
                                                ans_list = key.split(';')
                                                ans_list = [x.strip() for x in ans_list]
                                                yaml_str += "\n      - answers:"
                                                for ans_value in ans_list:
                                                    yaml_str += "\n          - '"+ans_value+"'"
                                                    written_answers.append(ans_value)
                                                yaml_str += "\n        goto:"
                                                gotos = node.goto_chain[key].strip('][').split(", ")
                                                for i in range(len(gotos)):
                                                    yaml_str += "\n          - "+gotos[i]
                                        elif ans in key and node.goto_chain[key]!='' and ';' not in key:
                                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                                conditional_goto_str = self.write_conditional_goto(key)
                                                yaml_str += conditional_goto_str
                                                yaml_str += "\n        goto:"
                                                gotos = node.goto_chain[key].strip('][').split(", ")
                                                #print("show more gotos:", gotos)
                                                for i in range(len(gotos)):
                                                    yaml_str += "\n          - "+gotos[i]
                                                processed_keys.add(key)
                                            else:
                                                gotos_check = node.goto_chain[key]
                                                if isinstance(gotos_check, list):
                                                    gotos = gotos_check
                                                else:
                                                    gotos = node.goto_chain[key].strip('][').split(", ")
                                                if "'" in ans:
                                                    yaml_str += '\n      - answers:\n          - "'+ans+'"\n        goto: '
                                                else:
                                                    yaml_str += "\n      - answers:\n          - '"+ans+"'\n        goto: "
                                                if gotos == [] or gotos == ['']:
                                                    yaml_str += " []"
                                                else:    
                                                    for i in range(len(gotos)):
                                                        yaml_str += "\n          - "+gotos[i]
                                                processed_keys.add(key)
                                        else:
                                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                                conditional_goto_str = self.write_conditional_goto(key)
                                                yaml_str += conditional_goto_str
                                                yaml_str += "\n        goto:"
                                                gotos = node.goto_chain[key].strip('][').split(", ")
                                                #print('LOOPS: ', gotos)
                                                for i in range(len(gotos)):
                                                    yaml_str += "\n          - "+gotos[i]
                                                processed_keys.add(key)
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "multi_" in node.data[0].lower():    
                try:
                    yaml_str += "\n  "+node.data[0]+":"
                    yaml_str += "\n    "+"text: "+node.data[1]
                    yaml_str += "\n    "+"type: multiple"
                    yaml_str += "\n    "+"source:"
                    yaml_str += "\n      "+"type: list"
                    yaml_str += "\n      "+"list:"
                    node.data[2:] = [choice.strip("- ") for choice in node.data[2:]]
                    for ans in node.data[2:]:
                        if ans.lower()=='yes' or ans.lower()=='no':
                            yaml_str += "\n        - '"+ans+"'"
                        else:
                            yaml_str += "\n        - "+ans
                    processed_keys = set()
                    yaml_str += '\n    branchQuestion: '+node.data[0]+""
                    if len(node.goto_chain.keys())==1:
                        #print(node.data[0], len(node.goto_chain.keys()), node.data[2:])
                        if '' not in node.goto_chain.keys(): 
                            yaml_str += "\n    "+"goto:"
                            for ans in node.data[2:]:
                                gotos = node.goto_chain[ans].strip('][').split(", ")
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                        else:
                            yaml_str += "\n    "+"goto:"
                            gotos = list(node.goto_chain.values())[0]
                            gotos = gotos.strip('][').split(", ")
                            for i in range(len(gotos)):
                                yaml_str += "\n      - "+gotos[i]
                    elif len(node.goto_chain.keys())>1:
                        print(node.data[2:],node.goto_chain,'\n')
                        # for ans in node.data[2:]:
                        #     if ans.lower()=='yes' or ans.lower()=='no':
                        #         yaml_str += "\n          - '"+ans+"'"
                        #     else:
                        #         yaml_str += "\n          - "+ans
                        yaml_str += '\n    conditionalGoto:'

                        for ans in node.data[2:]:
                            # if ans == 'Production' or ans == 'Non Production' or ans == 'Non-Production':
                            #     if ans in node.goto_chain.keys() and node.goto_chain[ans]!='':
                            #         yaml_str += "\n      - answers:\n          - '"+ans+"'\n        goto:"
                            #         gotos = node.goto_chain[ans].strip('][').split(", ")
                            #         for i in range(len(gotos)):
                            #             yaml_str += "\n          - "+gotos[i]
                            #     else:
                            #         continue
                            #else:
                                for key in node.goto_chain.keys():   
                                    if key in processed_keys:
                                        continue            
                                    elif ans in key and node.goto_chain[key]!='' and ';' not in key:
                                        if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                            conditional_goto_str = self.write_conditional_goto(key)
                                            yaml_str += conditional_goto_str
                                            yaml_str += "\n        goto:"
                                            gotos = node.goto_chain[key].strip('][').split(", ")
                                            #print("show more gotos:", gotos)
                                            if gotos == [] or gotos == ['']:
                                                yaml_str += " []"
                                            else:    
                                                for i in range(len(gotos)):
                                                    yaml_str += "\n          - "+gotos[i]
                                            processed_keys.add(key)
                                        else:
                                            #print('here')
                                            gotos_check = node.goto_chain[key]
                                            if isinstance(gotos_check, list):
                                                gotos = gotos_check
                                            else:
                                                gotos = node.goto_chain[key].strip('][').split(", ")
                                            yaml_str += "\n      - operation: includes"
                                            yaml_str += "\n        args:"
                                            yaml_str += "\n          - question: "+node.data[0]
                                            yaml_str += "\n            multiValued: true"
                                            
                                            yaml_str += "\n          - '"+ans+"'"
                                            yaml_str += "\n        associateAnswerItem: "+ans
                                            written_answers.append(ans)
                                            yaml_str += "\n        multiple: true"
                                            yaml_str += "\n        goto:"
                                            for i in range(len(gotos)):
                                                yaml_str += "\n          - "+gotos[i]
                                    else:
                                        #print('continue')
                                        if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                            conditional_goto_str = self.write_conditional_goto(key)
                                            yaml_str += conditional_goto_str
                                            yaml_str += "\n        goto:"
                                            gotos = node.goto_chain[key].strip('][').split(", ")
                                            #print('LOOPS: ', gotos)
                                            if gotos == [] or gotos == ['']:
                                                yaml_str += " []"
                                            else:    
                                                for i in range(len(gotos)):
                                                    yaml_str += "\n          - "+gotos[i]
                                            processed_keys.add(key)
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "filter_" in node.data[0].lower() or "silver_" in node.data[0].lower(): 
                #print("Processing filter_ or silver_ node...") 
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    #type: text\n"                        
                    yaml_str += "    #validation:\n"
                    yaml_str += "      #type: regex\n"
                    yaml_str += '      #value: "^(\\\S|\\\s){1,200}$"\n'
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: choices\n"
                    yaml_str += "    "+"display: '{unit_code} {description} ({short_description})'\n"
                    yaml_str += "    "+"filter: true\n"
                    yaml_str += "    "+"key: unit_code\n"
                    yaml_str += "    "+"source:\n"
                    yaml_str += "      "+"type: url\n"
                    yaml_str += "      "+"url: api/v1/rtasq/units?project_code={project_code}&subsidiary_code={subsidiary_code}&contract_external_reference_key={contract_external_reference_key}&external_system={external_system}"+'\n'
                    self.to_write.remove(node.data[0])
                    if len(node.data)>2:
                        yaml_str += '      filterResults:'   
                        filter_list = node.data[2:]
                        #print("FILTER NODE:", filter_list)   
                        filter_results_str = self.write_filter_results_v2(filter_list)
                        yaml_str += filter_results_str
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #         yaml_str += "\n    - "+gotos[i]
                    elif len(node.goto_chain.keys())>1:
                        yaml_str += '    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            #print(key)
                            #print(value)
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                #gotos = value.strip('][').split(", ")
                                gotos = value
                                #print('number', len(gotos), type(gotos), gotos)
                                if gotos == [] or gotos == ['']:
                                    yaml_str += " []"
                                else:    
                                    if type(gotos) is str:
                                        yaml_str += "\n          - "+gotos
                                    else:
                                        for i in range(len(gotos)):
                                            yaml_str += "\n          - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "num_" in node.data[0].lower(): 
                #print("Processing num_ node...") 
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: decimal\n"
                    yaml_str += "    "+"validation:\n"
                    yaml_str += "      "+"type: regex\n"
                    yaml_str += "      "+'value: "^\\\d+\\\.?\\\d*$"'+'\n'
                    self.to_write.remove(node.data[0])
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #         yaml_str += "\n     - "+gotos[i]
                    print(node.data[0], len(node.goto_chain.keys()), node.goto_chain)
                    if len(node.goto_chain.keys())>1:
                        yaml_str += '    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            #print(key)
                            #print(value)
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                #gotos = value.strip('][').split(", ")
                                gotos = value
                                #sprint('number', len(gotos), type(gotos), gotos)
                                if gotos == [] or gotos == ['']:
                                    yaml_str += " []"
                                else:    
                                    if type(gotos) is str:
                                        yaml_str += "\n          - "+gotos
                                    else:
                                        for i in range(len(gotos)):
                                            yaml_str += "\n          - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "text_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: text\n"
                    yaml_str += "    "+"validation:\n"
                    yaml_str += "      "+"type: regex\n"
                    yaml_str += "      "+'value: "^(\\\S|\\\s){1,200}$"'+'\n'
                    self.to_write.remove(node.data[0])
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #         yaml_str += "\n    - "+gotos[i]
                    if len(node.goto_chain.keys())>1:
                        yaml_str += '    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            #print(key)
                            #print(value)
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                #gotos = value.strip('][').split(", ")
                                gotos = value
                                #print('number', gotos)
                                if gotos == [] or gotos == ['']:
                                    yaml_str += " []"
                                else:    
                                    if type(gotos) is str:
                                        yaml_str += "\n          - "+gotos
                                    else:
                                        for i in range(len(gotos)):
                                            yaml_str += "\n          - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "pic_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: multi-photo\n"
                    yaml_str += "    "+"minPhotos: 1\n"
                    yaml_str += "    "+"maxPhotos: 50\n"
                    if node.data[2].isdigit():
                        yaml_str += "    "+"defaultDocumentCodeId: "+node.data[2]+"\n"
                    self.to_write.remove(node.data[0])
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #         yaml_str += "\n    - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "picsingle_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: photo\n"
                    yaml_str += "      "+"validation:\n"
                    yaml_str += "        "+"type: regex\n"
                    yaml_str += "        "+"value: '.*'\n"
                    self.to_write.remove(node.data[0])
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #       yaml_str += "\n    - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "map_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: map\n"
                    yaml_str += "    "+"source:\n"
                    yaml_str += "      "+"type: list\n"
                    yaml_str += "      "+"list:\n"
                    yaml_str += "        "+"- '{device_location}'\n"
                    self.to_write.remove(node.data[0])
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #       yaml_str += "\n    - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "swipe_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: swipe\n"
                    self.to_write.remove(node.data[0])
                    if len(node.goto_chain.keys())==1:
                        yaml_str += "    "+"goto:"
                        gotos = list(node.goto_chain.values())[0]
                        gotos = gotos.strip('][').split(", ")
                        for i in range(len(gotos)):
                            yaml_str += "\n    - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "range_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: range\n"
                    self.to_write.remove(node.data[0])
                    if len(node.goto_chain.keys())==1:
                        yaml_str += "    "+"goto:"
                        gotos = list(node.goto_chain.values())[0]
                        gotos = gotos.strip('][').split(", ")
                        for i in range(len(gotos)):
                            yaml_str += "\n    - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "qr_" in node.data[0].lower():  
                try:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: qr\n"
                    yaml_str += "    "+"validation:\n"
                    yaml_str += "      "+"type: regex\n"
                    yaml_str += "      "+"value: '.*'\n"
                    self.to_write.remove(node.data[0])
                    if len(node.goto_chain.keys())==1:
                        yaml_str += "    "+"goto:"
                        gotos = list(node.goto_chain.values())[0]
                        gotos = gotos.strip('][').split(", ")
                        for i in range(len(gotos)):
                            yaml_str += "\n    - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
        elif node.type.lower() == "predefined process" and (node.data[0].lower()!='end loop' or node.data[0].lower()!='looping question'):
            try:
                #print(node.goto_chain)
                if "msl_" in node.data[0].lower():
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: choices\n"
                    yaml_str += "    "+"display: '{unit_code} {description} ({short_description})'\n"
                    yaml_str += "    "+"filter: true\n"
                    yaml_str += "    "+"key: unit_code\n"
                    yaml_str += "    "+"source:\n"
                    yaml_str += "      "+"type: url\n"
                    yaml_str += "      "+"url: api/v1/rtasq/units?project_code={project_code}&subsidiary_code={subsidiary_code}&contract_external_reference_key={contract_external_reference_key}&external_system={external_system}"+'\n'
                else:
                    yaml_str += "\n  "+node.data[0]+":\n"
                    yaml_str += "    "+"text: "+node.data[1]+"\n"
                    yaml_str += "    "+"type: number\n"
                    yaml_str += "    "+"validation:\n"
                    yaml_str += "      "+"type: regex\n"
                    yaml_str += "      "+'value: "^\\\\d+$"'+'\n'
                self.to_write.remove(node.data[0])
                if len(node.goto_chain.keys())==1:
                    if "msl_" in node.data[0].lower():
                        yaml_str += "    "+"loop:\n"
                        yaml_str += "      "+"count:\n"
                        yaml_str += "        "+"question: "+node.data[0]+"\n"
                        yaml_str += "        "+"multiValued: true\n"
                        yaml_str += "    "+"goto:"
                    else: 
                        yaml_str += "    "+"loop:\n      count:\n        question: "+node.data[0]+"\n    goto:"
                    gotos = list(node.goto_chain.values())[0]
                    gotos = gotos.strip('][').split(", ")
                    for i in range(len(gotos)):
                        yaml_str += "\n      - "+gotos[i]
                elif len(node.goto_chain.keys())>1:
                    if 'loop' in node.goto_chain:
                    
                        if "msl_" in node.data[0].lower():
                            yaml_str += "    "+"loop:\n"
                            yaml_str += "      "+"count:\n"
                            yaml_str += "        "+"question: "+node.data[0]+"\n"
                            yaml_str += "        "+"multiValued: true\n"
                            yaml_str += "    "+"goto:"
                        else:
                            yaml_str += "    "+"loop:\n      count:\n        question: "+node.data[0]+"\n    goto:"

                        gotos = list(node.goto_chain.values())[0]
                        gotos = gotos.strip('][').split(", ")
                        for i in range(len(gotos)):
                            yaml_str += "\n      - "+gotos[i]
                        #print('here')

                    
                    else: 
                        if "msl_" in node.data[0].lower():
                            yaml_str += "    "+"loop:\n"
                            yaml_str += "      "+"count:\n"
                            yaml_str += "        "+"question: "+node.data[0]+"\n"
                            yaml_str += "        "+"multiValued: true\n"
                            yaml_str += "    "+"conditionalGoto:"
                        else:
                            yaml_str += "    "+"loop:\n      count:\n        question: "+node.data[0]+"\n    conditionalGoto:"
                            #print('here')

                        for key in node.goto_chain.keys():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = node.goto_chain[key].strip('][').split(", ")
                                #print('LOOPS: ', gotos)
                                for i in range(1, len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
            except:
                logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
        elif node.type.lower() == 'connector':
            #print("Processing Connector node...")
            qnode= self.search(node.data[0], dict_first=True, type=['process', 'predefined process'])
            self.populate_goto_chains_util(root=qnode)
            self.preorderTraversal(qnode,self.write_node_v2)
            # print('Questions: ', qnode.as_list())
            self.write_node_v2(qnode)
            #print(yaml_str)
                
        #print("Generated YAML:", yaml_str)
        self.nav_file.write(yaml_str)
        return yaml_str    
    

    def write_nav_v3(self, treename, treeversion, contextvariables, branch_name, left_margin=4):        
        #print('fail safe')
        tree_name=treename
        tree_version=treeversion
        context_variables_list = str(contextvariables).split(",")
        context_variables_list = [x.strip() for x in context_variables_list]
        yaml_str = 'Id: null\napplication: rtn\nname: '+tree_name+'\nversion: '+tree_version+'\nschemaVersion: "2.0"\ndialogueSchemaVersion: "2.0"\ncontext:'
        for index in range(len(context_variables_list)):
            try:
                yaml_str += '\n  - '+context_variables_list[index]
            except:
                logging.error('COULD NOT WRITE CONTEXT VARIABLE "'+context_variables_list[index]+'" TO NAVIGATION FILE')
        root = self.wireframe[0].children[0][0].data[0]
        #print(root)
        root_list = root.split(' ') #for the 'if statement'.
        #print(root_list)
        if root_list[0] in op.context_variables:
            yaml_str+='\nroot:\n  conditionalGoto:\n'
            combine_roots = [self.wireframe[0].children[0][0].data[0], self.wireframe[1].children[0][0].data[0], self.wireframe[2].children[0][0].data[0]]
            #print(combine_roots)
            for i in combine_roots:
                root_condition = i.split(' ')
                yaml_str+=self.spaces(left_margin)+"- operation: '"+root_condition[1]+"'\n"
                yaml_str+=self.spaces(left_margin+2)+'args:\n'
                yaml_str+=self.spaces(left_margin+4)+'- context: '+root_condition[0]+'\n'
                yaml_str+=self.spaces(left_margin+4)+"- '"+root_condition[2]+"'\n"
                yaml_str+=self.spaces(left_margin+2)+'goto:\n'
                yaml_str+=self.spaces(left_margin+4)+"- "+root_condition[3]+"\n"
        else:
            yaml_str+='\nroot:\n  goto:\n    - '+root+''
        yaml_str+='\nforms:'
        self.nav_file.write(yaml_str) 
        yaml_str=''
        self.qnames_to_write(branch_name=branch_name)
        #print(self.to_write)
        for branch in self.wireframe:
            self.preorderTraversal(branch.children[0][0], self.write_node_v3)
        
        if len(self.to_write)>0:
            #print('\n',self.to_write,'\n')
            for qname in self.to_write:
                # try:
                node=self.search(target=qname, dict_first=True)
                self.write_node_v3(node)
                # except:
                #     print('failed to write ', qname)         

    def write_node_v3(self, node, *args):
        #print(len(self.to_write), node.data[0])
        #print(f"Entering write_node_v3 with node: {node}")
        written_answers = []
        #print("Node type:", node.type.lower())
        #print("Node data:", node.data)
        #print("Node children:", node.children)
        #print("Node chain:", node.goto_chain)
       # here is where we need to stop the looping 
        if node.data[0] not in self.to_write:

            return
        # else:
        #     print("Current node:", node)
        yaml_str = ""
        if node.type.lower() == "preparation": 
            if "form_" in node.data[0].lower() or "formLIN_" in node.data[0]:
                try:
                    if len(node.data) == 1:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n        questions:"
                    elif len(node.data) == 2 and "section_" not in node.data[1].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"text: "+node.data[1]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n        questions:"
                    elif len(node.data) == 2 and "section_" in node.data[1].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[1]+""
                        yaml_str += "\n        questions:"
                    elif len(node.data) == 3 and "section_" in node.data[2].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"text: "+node.data[1]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[2]+""
                        yaml_str += "\n        questions:"
                    elif len(node.data) == 3 and "section_" in node.data[1].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[1]+""
                        yaml_str += "\n        text: "+node.data[2]
                        yaml_str += "\n        questions:"
                    elif len(node.data) == 4 and "section_" in node.data[2].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"text: "+node.data[1]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[2]+""
                        yaml_str += "\n        text: "+node.data[3]
                        yaml_str += "\n        questions:"
                    elif "loop:" in node.data[1].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        if "multi_" in node.data[2].lower():
                            yaml_str += "\n    "+"loop:\n"
                            yaml_str += "      "+"count:\n"
                            yaml_str += "        "+"question: "+node.data[2]+"\n"
                            yaml_str += "        "+"multiValued: true\n"
                            yaml_str += "    "+"goto:"
                        else: 
                            yaml_str += "\n    "+"loop:\n      count:\n        question: "+node.data[2]+"\n    goto:"
                        node.data[3:] = [choice.strip() for choice in node.data[3:]]
                        for i in node.data[3:]:
                            yaml_str += "\n      - "+i

                        yaml_str += "\n    "+"sections:"
                    elif "loop:" in node.data[2].lower() and "section_" not in node.data[1].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"text: "+node.data[1]
                        if "multi_" in node.data[3].lower():
                            yaml_str += "\n    "+"loop:\n"
                            yaml_str += "      "+"count:\n"
                            yaml_str += "        "+"question: "+node.data[3]+"\n"
                            yaml_str += "        "+"multiValued: true\n"
                            yaml_str += "    "+"goto:"
                        else: 
                            yaml_str += "\n    "+"loop:\n      count:\n        question: "+node.data[3]+"\n    goto:"
                        node.data[4:] = [choice.strip() for choice in node.data[4:]]
                        for i in node.data[4:]:
                            yaml_str += "\n      - "+i

                        yaml_str += "\n    "+"sections:"
                    elif "loop:" in node.data[2].lower() and "section_" not in node.data[1].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        if "multi_" in node.data[3].lower():
                            yaml_str += "\n    "+"loop:\n"
                            yaml_str += "      "+"count:\n"
                            yaml_str += "        "+"question: "+node.data[3]+"\n"
                            yaml_str += "        "+"multiValued: true\n"
                            yaml_str += "    "+"goto:"
                        else: 
                            yaml_str += "\n    "+"loop:\n      count:\n        question: "+node.data[3]+"\n    goto:"
                        node.data[4:] = [choice.strip() for choice in node.data[4:]]
                        for i in node.data[4:]:
                            yaml_str += "\n      - "+i

                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[1]+""
                        yaml_str += "\n        questions:"
                    elif "loop:" in node.data[3].lower() and "section_" in node.data[2].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"text: "+node.data[1]
                        if "multi_" in node.data[4].lower():
                            yaml_str += "\n    "+"loop:\n"
                            yaml_str += "      "+"count:\n"
                            yaml_str += "        "+"question: "+node.data[4]+"\n"
                            yaml_str += "        "+"multiValued: true\n"
                            yaml_str += "    "+"goto:"
                        else: 
                            yaml_str += "\n    "+"loop:\n      count:\n        question: "+node.data[4]+"\n    goto:"
                        node.data[5:] = [choice.strip() for choice in node.data[5:]]
                        for i in node.data[5:]:
                            yaml_str += "\n      - "+i

                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[2]+""
                        yaml_str += "\n        questions:"
                    elif "loop:" in node.data[3].lower() and "section_" in node.data[1].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        if "multi_" in node.data[4].lower():
                            yaml_str += "\n    "+"loop:\n"
                            yaml_str += "      "+"count:\n"
                            yaml_str += "        "+"question: "+node.data[4]+"\n"
                            yaml_str += "        "+"multiValued: true\n"
                            yaml_str += "    "+"goto:"
                        else: 
                            yaml_str += "\n    "+"loop:\n      count:\n        question: "+node.data[4]+"\n    goto:"
                        node.data[5:] = [choice.strip() for choice in node.data[5:]]
                        for i in node.data[5:]:
                            yaml_str += "\n      - "+i

                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[1]+""
                        yaml_str += "\n        text: "+node.data[2]+""
                        yaml_str += "\n        questions:"
                    elif "loop:" in node.data[4].lower() and "section_" in node.data[2].lower():
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"text: "+node.data[1]
                        if "multi_" in node.data[5].lower():
                            yaml_str += "\n    "+"loop:\n"
                            yaml_str += "      "+"count:\n"
                            yaml_str += "        "+"question: "+node.data[5]+"\n"
                            yaml_str += "        "+"multiValued: true\n"
                            yaml_str += "    "+"goto:"
                        else: 
                            yaml_str += "\n    "+"loop:\n      count:\n        question: "+node.data[5]+"\n    goto:"
                        node.data[6:] = [choice.strip() for choice in node.data[6:]]
                        for i in node.data[6:]:
                            yaml_str += "\n      - "+i

                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[2]+""
                        yaml_str += "\n        text: "+node.data[3]+""
                        yaml_str += "\n        questions:"
                    self.to_write.remove(node.data[0])

                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE') 
            elif "section_" in node.data[0].lower():
                try:
                    if len(node.data) > 1: 
                        yaml_str += "\n      - section: "+node.data[0]+""
                        yaml_str += "\n        text: "+node.data[1]
                        yaml_str += "\n        questions:"
                    else: 
                        yaml_str += "\n      - section: "+node.data[0]+""
                        yaml_str += "\n        questions:"

                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')  

            elif "end_" in node.data[0].lower() and len(node.goto_chain.keys())>=1:
                #print('setting')
                #print(node.data)
                #print(node.goto_chain.keys())
                #print(node.goto_chain)
                processed_keys = set()
                # if len(node.goto_chain.keys())==1:
                #     #print(node.data[0], len(node.goto_chain.keys()), node.data[2:])
                #     if '' not in node.goto_chain.keys(): 
                #         yaml_str += "\n    "+"goto:"
                #         for ans in node.data[2:]:
                #             gotos = node.goto_chain[ans].strip('][').split(", ")
                #             gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                #             for i in range(len(gotos)):
                #                 yaml_str += "\n          - "+gotos[i]
                #     else:
                #         yaml_str += "\n    "+"goto:"
                #         gotos = list(node.goto_chain.values())[0]
                #         gotos = gotos.strip('][').split(", ")
                #         gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                #         for i in range(len(gotos)):
                #             yaml_str += "\n      - "+gotos[i]
                if len(node.goto_chain.keys())>1:
                    #print(node.data[2:],node.goto_chain,'\n')
                    yaml_str += '\n    conditionalGoto:'
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #         yaml_str += "\n     - "+gotos[i]
                    #print(node.data[0], len(node.goto_chain.keys()), node.goto_chain)
                    for key in node.goto_chain.keys():
                        #print('enter sandman', node.goto_chain[key])
                        if node.goto_chain[key] != [] :
                            if node.goto_chain[key] != '':
                                if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                    conditional_goto_str = self.write_conditional_goto(key)
                                    yaml_str += conditional_goto_str
                                    yaml_str += "\n        goto:"
                                    gotos_check = node.goto_chain[key]
                                    if isinstance(gotos_check, list):
                                        gotos = gotos_check
                                    else:
                                        gotos = node.goto_chain[key].strip('][').split(", ")
                                    gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                    #print('LOOPS: ', gotos)
                                    for i in range(len(gotos)):
                                        yaml_str += "\n          - "+gotos[i]
                                    processed_keys.add(key)
                                elif len(node.data) > 1:
                                    ans_list = key.split(';')
                                    ans_list = [x.strip() for x in ans_list]
                                    #print('here')
                                    gotos_check = node.goto_chain[key]
                                    if isinstance(gotos_check, list):
                                        gotos = gotos_check
                                    else:
                                        gotos = node.goto_chain[key].strip('][').split(", ")
                                    gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                    yaml_str += "\n      - operation: includes"
                                    yaml_str += "\n        args:"
                                    yaml_str += "\n          - question: "+node.data[1]
                                    yaml_str += "\n            multiValued: true"
                                    for ans_value in ans_list:
                                        yaml_str += "\n          - '"+ans_value+"'"
                                        yaml_str += "\n        associateAnswerItem: "+ans_value
                                        written_answers.append(ans_value)
                                    yaml_str += "\n        multiple: true"
                                    yaml_str += "\n        goto:"
                                    for i in range(len(gotos)):
                                        yaml_str += "\n          - "+gotos[i]
                                    processed_keys.add(key)
                                else:
                                    ans_list = key.split(';')
                                    ans_list = [x.strip() for x in ans_list]
                                    yaml_str += "\n      - answers:"
                                    for ans_value in ans_list:
                                        yaml_str += "\n          - '"+ans_value+"'"
                                        written_answers.append(ans_value)
                                    yaml_str += "\n        goto:"
                                    gotos = node.goto_chain[key].strip('][').split(", ")
                                    #print('The list of gotos:', gotos)
                                    gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                    for i in range(len(gotos)):
                                        yaml_str += "\n          - "+gotos[i]
                                    processed_keys.add(key)
                        else:
                            continue
                #self.to_write.remove(node.data[0])
                            

        # elif node.type.lower() == "stored data":
        #     if "section_" in node.data[0].lower():
        #         try:
        #             yaml_str += "\n      - section: "+node.data[0]+""
        #             yaml_str += "\n        text: "+node.data[1]
        #             yaml_str += "\n        questions:"
        #             self.to_write.remove(node.data[0])
        #         except:
        #             logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')  

        elif node.type.lower() == "process":
            #print("Processing Process node...")
            if ("choice_" in node.data[0].lower() or "choiceLIN_" in node.data[0]):    
                try:
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+""
                        yaml_str += "\n            text: "+node.data[1]
                        yaml_str += "\n            type: choices"
                        if '_op_' in node.data[0]:
                            yaml_str += "\n            required: false"
                        
                        yaml_str += "\n            source:"
                        yaml_str += "\n              type: list"
                        yaml_str += "\n              list:"
                        node.data[2:] = [choice.strip() for choice in node.data[2:]]
                        for ans in node.data[2:]:
                            if ans.lower()=='yes' or ans.lower()=='no':
                                yaml_str += "\n                - '"+ans+"'"
                            else:
                                yaml_str += "\n                - "+ans
                    else: 
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:"
                        yaml_str += "\n          - question: "+node.data[0]
                        yaml_str += "\n            text: "+node.data[1]
                        yaml_str += "\n            type: choices"
                        
                        yaml_str += "\n            source:"
                        yaml_str += "\n              type: list"
                        yaml_str += "\n              list:"
                        node.data[2:] = [choice.strip() for choice in node.data[2:]]
                        for ans in node.data[2:]:
                            if ans.lower()=='yes' or ans.lower()=='no':
                                yaml_str += "\n                - '"+ans+"'"
                            else:
                                yaml_str += "\n                - "+ans
                    self.to_write.remove(node.data[0])

                    processed_keys = set()
                    if len(node.goto_chain.keys())==1:
                        #print(node.data[0], len(node.goto_chain.keys()), node.data[2:])
                        if '' not in node.goto_chain.keys(): 
                            yaml_str += "\n    "+"goto:"
                            for ans in node.data[2:]:
                                gotos = node.goto_chain[ans].strip('][').split(", ")
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                        else:
                            yaml_str += "\n    "+"goto:"
                            gotos = list(node.goto_chain.values())[0]
                            gotos = gotos.strip('][').split(", ")
                            gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                            for i in range(len(gotos)):
                                yaml_str += "\n      - "+gotos[i]
                    elif len(node.goto_chain.keys())>1:
                        # print('here')
                        #print(node.data[2:],node.goto_chain,'\n')
                        # for ans in node.data[2:]:
                        #     if ans.lower()=='yes' or ans.lower()=='no':
                        #         yaml_str += "\n          - '"+ans+"'"
                        #     else:
                        #         yaml_str += "\n          - "+ans
                        yaml_str += '\n    conditionalGoto:'
                        for ans in node.data[2:]:
                            if ans == 'Production' or ans == 'Non Production' or ans == 'Non-Production':
                                if ans in node.goto_chain.keys() and node.goto_chain[ans]!='':
                                    yaml_str += "\n      - answers:\n          - '"+ans+"'\n        goto:"
                                    gotos = node.goto_chain[ans].strip('][').split(", ")
                                    gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                    for i in range(len(gotos)):
                                        yaml_str += "\n          - "+gotos[i]
                                else:
                                    continue
                            else:
                                for key in node.goto_chain.keys():   
                                    if key in processed_keys:
                                        continue            
                                    if ans in key and node.goto_chain[key]!='' and ';' in key:
                                        if ans not in written_answers:
                                            ans_list = key.split(';')
                                            ans_list = [x.strip() for x in ans_list]
                                            yaml_str += "\n      - answers:"
                                            for ans_value in ans_list:
                                                yaml_str += "\n          - '"+ans_value+"'"
                                                written_answers.append(ans_value)
                                            yaml_str += "\n        goto:"
                                            gotos = node.goto_chain[key].strip('][').split(", ")
                                            gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                            for i in range(len(gotos)):
                                                yaml_str += "\n          - "+gotos[i]
                                    elif ans in key and node.goto_chain[key]!='' and ';' not in key:
                                        if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                            conditional_goto_str = self.write_conditional_goto(key)
                                            yaml_str += conditional_goto_str
                                            yaml_str += "\n        goto:"
                                            gotos = node.goto_chain[key].strip('][').split(", ")
                                            gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                            #print("show more gotos:", gotos)
                                            for i in range(len(gotos)):
                                                yaml_str += "\n          - "+gotos[i]
                                            processed_keys.add(key)
                                        else:
                                            gotos_check = node.goto_chain[key]
                                            if isinstance(gotos_check, list):
                                                gotos = gotos_check
                                            else:
                                                gotos = node.goto_chain[key].strip('][').split(", ")
                                            gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                            if "'" in ans:
                                                yaml_str += '\n      - answers:\n          - "'+ans+'"\n        goto: '
                                            else:
                                                yaml_str += "\n      - answers:\n          - '"+ans+"'\n        goto: "
                                            for i in range(len(gotos)):
                                                yaml_str += "\n          - "+gotos[i]
                                    else:
                                        #print('continue')
                                        if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                            conditional_goto_str = self.write_conditional_goto(key)
                                            yaml_str += conditional_goto_str
                                            yaml_str += "\n        goto:"
                                            gotos = node.goto_chain[key].strip('][').split(", ")
                                            gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                            #print('LOOPS: ', gotos)
                                            for i in range(len(gotos)):
                                                yaml_str += "\n          - "+gotos[i]
                                            processed_keys.add(key)
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE') 
            elif ("multi_" in node.data[0].lower() or "multiLIN_" in node.data[0]):    
                try:
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+""
                        yaml_str += "\n            text: "+node.data[1]
                        if '_op_' in node.data[0]:
                            yaml_str += "\n            required: false"
                        yaml_str += "\n            type: multiple"
                        
                        yaml_str += "\n            source:"
                        yaml_str += "\n              type: list"
                        yaml_str += "\n              list:"
                    else: 
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:"
                        yaml_str += "\n          - question: "+node.data[0]
                        yaml_str += "\n            text: "+node.data[1]
                        yaml_str += "\n            type: multiple"
                        
                        yaml_str += "\n            source:"
                        yaml_str += "\n              type: list"
                        yaml_str += "\n              list:"
                    node.data[2:] = [choice.strip("- ") for choice in node.data[2:]]
                    for ans in node.data[2:]:
                        if ans.lower()=='yes' or ans.lower()=='no':
                            yaml_str += "\n                - '"+ans+"'"
                        else:
                            yaml_str += "\n                - "+ans
                    processed_keys = set()
                    yaml_str += '\n    branchQuestion: '+node.data[0]+""
                    if len(node.goto_chain.keys())==1:
                        #print(node.data[0], len(node.goto_chain.keys()), node.data[2:])
                        if '' not in node.goto_chain.keys(): 
                            yaml_str += "\n    "+"goto:"
                            for ans in node.data[2:]:
                                gotos = node.goto_chain[ans].strip('][').split(", ")
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                        else:
                            yaml_str += "\n    "+"goto:"
                            gotos = list(node.goto_chain.values())[0]
                            gotos = gotos.strip('][').split(", ")
                            gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                            for i in range(len(gotos)):
                                yaml_str += "\n      - "+gotos[i]
                    elif len(node.goto_chain.keys())>1:
                        #print(node.data[2:],node.goto_chain,'\n')
                        yaml_str += '\n    conditionalGoto:'

                        for ans in node.data[2:]:
                            for key in node.goto_chain.keys():   
                                if key in processed_keys:
                                    continue            
                                elif ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                    #print('continue')
                                    conditional_goto_str = self.write_conditional_goto(key)
                                    yaml_str += conditional_goto_str
                                    yaml_str += "\n        goto:"
                                    gotos = node.goto_chain[key].strip('][').split(", ")
                                    gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                    #print('LOOPS: ', gotos)
                                    for i in range(len(gotos)):
                                        yaml_str += "\n          - "+gotos[i]
                                    processed_keys.add(key)
                                else:
                                    #print('here')
                                    gotos_check = node.goto_chain[key]
                                    if isinstance(gotos_check, list):
                                        gotos = gotos_check
                                    else:
                                        gotos = node.goto_chain[key].strip('][').split(", ")
                                    gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                    yaml_str += "\n      - operation: includes"
                                    yaml_str += "\n        args:"
                                    yaml_str += "\n          - question: "+node.data[0]
                                    yaml_str += "\n            multiValued: true"
                                    
                                    yaml_str += "\n          - '"+ans+"'"
                                    yaml_str += "\n        associateAnswerItem: "+ans
                                    written_answers.append(ans)
                                    yaml_str += "\n        multiple: true"
                                    yaml_str += "\n        goto:"
                                    for i in range(len(gotos)):
                                        yaml_str += "\n          - "+gotos[i]
                                    processed_keys.add(key)
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif ("num_" in node.data[0].lower() or "numLIN_" in node.data[0]): 
                #print("Processing num_ node...") 
                try:
                    if '_form' in node.data[0]: 
                        yaml_str += "\n          - question: "+node.data[0]+""
                        yaml_str += "\n            text: "+node.data[1]
                        yaml_str += "\n            type: decimal"
                        if '_op_' in node.data[0]:
                            yaml_str += "\n            required: false"
                        
                    else: 
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:" 
                        yaml_str += "\n          - question: "+node.data[0]
                        yaml_str += "\n            text: "+node.data[1]
                        yaml_str += "\n            type: decimal"
                        
                    self.to_write.remove(node.data[0])
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #         yaml_str += "\n     - "+gotos[i]
                    # print(node.data[0], len(node.goto_chain.keys()), node.goto_chain)
                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif ("text_" in node.data[0].lower() or "textLIN_" in node.data[0]):  
                #print('enter text node')
                try:
                    if '_form' in node.data[0]:
                        #print('enter _form node')
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            text: "+node.data[1]+"\n"
                        yaml_str += "            type: text\n"
                        
                        yaml_str += "            validation:\n"
                        yaml_str += "              type: regex\n"
                        yaml_str += "              "'value: "^(\\\S|\\\s){1,200}$"'
                        if '_op_' in node.data[0]:
                            yaml_str += "\n            required: false"

                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:" 
                        yaml_str += "\n          - question: "+node.data[0]
                        yaml_str += "\n            text: "+node.data[1]
                        yaml_str += "\n            type: text"
                        
                        yaml_str += "\n            validation:"
                        yaml_str += "\n              type: regex"
                        yaml_str += "\n              "'value: "^(\\\S|\\\s){1,200}$"'
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #         yaml_str += "\n    - "+gotos[i]
                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif ("filter_" in node.data[0].lower() or "filterLIN_" in node.data[0]
                or "silver_" in node.data[0].lower() or "silverLIN_" in node.data[0]): 
                #print("Processing filter_ or silver_ node...") 
                try:
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "              #type: text\n"                        
                        yaml_str += "              #validation:\n"
                        yaml_str += "                #type: regex\n"
                        yaml_str += '                #value: "^(\\\S|\\\s){1,200}$"\n'
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: choices\n"
                        if '_op_' in node.data[0]:
                            yaml_str += "            required: false\n"
                        yaml_str += "            "+"display: '{unit_code} {description} ({short_description})'\n"
                        yaml_str += "            "+"filter: true\n"
                        yaml_str += "            "+"key: unit_code\n"
                        yaml_str += "            "+"source:\n"
                        yaml_str += "              "+"type: url\n"
                        yaml_str += "              "+"url: api/v1/rtasq/units?project_code={project_code}&subsidiary_code={subsidiary_code}&contract_external_reference_key={contract_external_reference_key}&external_system={external_system}"+'\n'
                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:" 
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "              #type: text\n"                        
                        yaml_str += "              #validation:\n"
                        yaml_str += "                #type: regex\n"
                        yaml_str += '                #value: "^(\\\S|\\\s){1,200}$"\n'
                        
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: choices\n"
                        yaml_str += "            "+"display: '{unit_code} {description} ({short_description})'\n"
                        yaml_str += "            "+"filter: true\n"
                        yaml_str += "            "+"key: unit_code\n"
                        yaml_str += "            "+"source:\n"
                        yaml_str += "              "+"type: url\n"
                        yaml_str += "              "+"url: api/v1/rtasq/units?project_code={project_code}&subsidiary_code={subsidiary_code}&contract_external_reference_key={contract_external_reference_key}&external_system={external_system}"+'\n'

                    if len(node.data)>2:
                        yaml_str += '            filterResults:\n'   
                        filter_list = node.data[2:]
                        #print("FILTER NODE:", filter_list)   
                        filter_results_str = self.write_filter_results_v3(filter_list)
                        yaml_str += filter_results_str
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #         yaml_str += "\n    - "+gotos[i]
                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "pic_" in node.data[0].lower() or "picLIN_" in node.data[0]:  
                try:
                    self.to_write.remove(node.data[0])
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: multi-photo\n"
                        
                        yaml_str += "            "+"minPhotos: 1\n"
                        yaml_str += "            "+"maxPhotos: 50"
                        if '_op_' in node.data[0]:
                            yaml_str += "\n            required: false"
                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:"
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: multi-photo\n"
                        
                        yaml_str += "            "+"minPhotos: 1\n"
                        yaml_str += "            "+"maxPhotos: 50"
                    if node.data[2].isdigit():
                        yaml_str += "            "+"defaultDocumentCodeId: "+node.data[2]+"\n"
                    else:
                        pass

                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #         yaml_str += "\n    - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "picsingle_" in node.data[0].lower() or "picsingleLIN_" in node.data[0]:  
                try:
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: photo\n"
                        yaml_str += "              "+"validation:\n"
                        yaml_str += "                "+"type: regex\n"
                        yaml_str += "                "+"value: '.*'\n"
                        if '_op_' in node.data[0]:
                            yaml_str += "            required: false\n"
                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:"
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: photo\n"
                        yaml_str += "              "+"validation:\n"
                        yaml_str += "                "+"type: regex\n"
                        yaml_str += "                "+"value: '.*'\n"

                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    self.to_write.remove(node.data[0])
                    # if len(node.goto_chain.keys())==1:
                    #     yaml_str += "    "+"goto:"
                    #     gotos = list(node.goto_chain.values())[0]
                    #     gotos = gotos.strip('][').split(", ")
                    #     for i in range(len(gotos)):
                    #         yaml_str += "\n    - "+gotos[i]
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "swipe_" in node.data[0].lower() or "swipeLIN_" in node.data[0]:  
                try:
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: swipe\n"
                        if '_op_' in node.data[0]:
                            yaml_str += "\n            required: false\n"
                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:"
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: swipe\n"
                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "map_" in node.data[0].lower() or "mapLIN_" in node.data[0]:  
                try:
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: map\n"
                        if '_op_' in node.data[0]:
                            yaml_str += "            required: false\n"
                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:"
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: map\n"
                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "range_" in node.data[0].lower() or "rangeLIN_" in node.data[0]:  
                try:
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: range\n"
                        if '_op_' in node.data[0]:
                            yaml_str += "            required: false\n"
                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:"
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: range\n"
                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif ("qr_" in node.data[0].lower() or "qrLIN_" in node.data[0]
                or "barcode_" in node.data[0].lower() or "barcodeLIN_" in node.data[0]):  
                try:
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: barcode\n"
                        if '_op_' in node.data[0]:
                            yaml_str += "            required: false\n"
                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:"
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: barcode\n"
                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')

            elif "tel_" in node.data[0].lower() or "telLIN_" in node.data[0]:  
                try:
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: tel\n"
                        if '_op_' in node.data[0]:
                            yaml_str += "            required: false\n"
                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:"
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: tel\n"
                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "yn_" in node.data[0].lower() or "ynLIN_" in node.data[0]:  
                try:
                    if '_form' in node.data[0]:
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: yes-no\n"
                        if '_op_' in node.data[0]:
                            yaml_str += "            required: false\n"
                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:"
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: yes-no\n"
                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
            elif "msl_" in node.data[0].lower() or "msl_" in node.data[0]:  
                try:
                    if (("msl_" in node.data[0].lower() or "mslLIN_" in node.data[0]) and "_form" in node.data[0].lower()):
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: multiple\n"
                        if '_op_' in node.data[0]:
                            yaml_str += "            required: false\n"
                        yaml_str += "            "+"display: '{unit_code} {description} ({short_description})'\n"
                        yaml_str += "            "+"filter: true\n"
                        yaml_str += "            "+"key: unit_code\n"
                        yaml_str += "            "+"source:\n"
                        yaml_str += "              "+"type: url\n"
                        yaml_str += "              "+"url: api/v1/rtasq/units?project_code={project_code}&subsidiary_code={subsidiary_code}&contract_external_reference_key={contract_external_reference_key}&external_system={external_system}"+'\n'

                    elif (("msl_" not in node.data[0].lower() or "mslLIN_" not in node.data[0]) and "_form" in node.data[0].lower()):
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: number\n"
                        yaml_str += "            "+"validation:\n"
                        yaml_str += "              "+"type: regex\n"
                        yaml_str += "              "+'value: "^\\\\d+$"'+'\n'
                        if '_op_' in node.data[0]:
                            yaml_str += "            required: false\n"

                    elif (("msl_" in node.data[0].lower() or "mslLIN_" in node.data[0]) and "_form" not in node.data[0].lower()):
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:" 
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: multiple\n"
                        yaml_str += "            "+"display: '{unit_code} {description} ({short_description})'\n"
                        yaml_str += "            "+"filter: true\n"
                        yaml_str += "            "+"key: unit_code\n"
                        yaml_str += "            "+"source:\n"
                        yaml_str += "              "+"type: url\n"
                        yaml_str += "              "+"url: api/v1/rtasq/units?project_code={project_code}&subsidiary_code={subsidiary_code}&contract_external_reference_key={contract_external_reference_key}&external_system={external_system}"+'\n'
                    else:
                        yaml_str += "\n  "+node.data[0]+":"
                        yaml_str += "\n    "+"form: "+node.data[0]
                        yaml_str += "\n    "+"sections:"
                        yaml_str += "\n      - section: "+node.data[0]+"_section"
                        yaml_str += "\n        questions:" 
                        yaml_str += "\n          - question: "+node.data[0]+"\n"
                        yaml_str += "            "+"text: "+node.data[1]+"\n"
                        yaml_str += "            "+"type: number\n"
                        yaml_str += "            "+"validation:\n"
                        yaml_str += "              "+"type: regex\n"
                        yaml_str += "              "+'value: "^\\\\d+$"'+'\n'
                    if len(node.goto_chain.keys())>1 and '_form' not in node.data[0]:
                        yaml_str += '\n    conditionalGoto:'
                        for key, value in node.goto_chain.items():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = value
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                for i in range(len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                    self.to_write.remove(node.data[0])
                except:
                    logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
                    
        elif node.type.lower() == "predefined process" and (node.data[0].lower()!='end loop' or node.data[0].lower()!='looping question'):
            try:
                print(node.goto_chain)
                print(len(node.goto_chain))
                if (("msl_" in node.data[0].lower() or "mslLIN_" in node.data[0]) and "_form" in node.data[0].lower()):
                    yaml_str += "\n          - question: "+node.data[0]+"\n"
                    yaml_str += "            "+"text: "+node.data[1]+"\n"
                    yaml_str += "            "+"type: multiple\n"
                    yaml_str += "            "+"display: '{unit_code} {description} ({short_description})'\n"
                    yaml_str += "            "+"filter: true\n"
                    yaml_str += "            "+"key: unit_code\n"
                    yaml_str += "            "+"source:\n"
                    yaml_str += "              "+"type: url\n"
                    yaml_str += "              "+"url: api/v1/rtasq/units?project_code={project_code}&subsidiary_code={subsidiary_code}&contract_external_reference_key={contract_external_reference_key}&external_system={external_system}"+'\n'

                elif (("msl_" not in node.data[0].lower() or "mslLIN_" not in node.data[0]) and "_form" in node.data[0].lower()):
                    yaml_str += "\n          - question: "+node.data[0]+"\n"
                    yaml_str += "            "+"text: "+node.data[1]+"\n"
                    yaml_str += "            "+"type: number\n"
                    yaml_str += "            "+"validation:\n"
                    yaml_str += "              "+"type: regex\n"
                    yaml_str += "              "+'value: "^\\\\d+$"'+'\n'

                elif (("msl_" in node.data[0].lower() or "mslLIN_" in node.data[0]) and "_form" not in node.data[0].lower()):
                    yaml_str += "\n  "+node.data[0]+":"
                    yaml_str += "\n    "+"form: "+node.data[0]
                    yaml_str += "\n    "+"sections:"
                    yaml_str += "\n      - section: "+node.data[0]+"_section"
                    yaml_str += "\n        questions:" 
                    yaml_str += "\n          - question: "+node.data[0]+"\n"
                    yaml_str += "            "+"text: "+node.data[1]+"\n"
                    yaml_str += "            "+"type: multiple\n"
                    yaml_str += "            "+"display: '{unit_code} {description} ({short_description})'\n"
                    yaml_str += "            "+"filter: true\n"
                    yaml_str += "            "+"key: unit_code\n"
                    yaml_str += "            "+"source:\n"
                    yaml_str += "              "+"type: url\n"
                    yaml_str += "              "+"url: api/v1/rtasq/units?project_code={project_code}&subsidiary_code={subsidiary_code}&contract_external_reference_key={contract_external_reference_key}&external_system={external_system}"+'\n'
                else:
                    yaml_str += "\n  "+node.data[0]+":"
                    yaml_str += "\n    "+"form: "+node.data[0]
                    yaml_str += "\n    "+"sections:"
                    yaml_str += "\n      - section: "+node.data[0]+"_section"
                    yaml_str += "\n        questions:" 
                    yaml_str += "\n          - question: "+node.data[0]+"\n"
                    yaml_str += "            "+"text: "+node.data[1]+"\n"
                    yaml_str += "            "+"type: number\n"
                    yaml_str += "            "+"validation:\n"
                    yaml_str += "              "+"type: regex\n"
                    yaml_str += "              "+'value: "^\\\\d+$"'+'\n'
                self.to_write.remove(node.data[0])
                        
                if len(node.goto_chain.keys())==1:
                    if "msl_" in node.data[0].lower():
                        yaml_str += "    "+"loop:\n"
                        yaml_str += "      "+"count:\n"
                        yaml_str += "        "+"question: "+node.data[0]+"\n"
                        yaml_str += "        "+"multiValued: true\n"
                        yaml_str += "    "+"goto:"
                    else: 
                        yaml_str += "    "+"loop:\n      count:\n        question: "+node.data[0]+"\n    goto:"
                    gotos = list(node.goto_chain.values())[0]
                    gotos = gotos.strip('][').split(", ")
                    gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                    for i in range(len(gotos)):
                        yaml_str += "\n      - "+gotos[i]
                elif len(node.goto_chain.keys())>1:
                    first_key = next(iter(node.goto_chain))
                    if first_key == 'loop':
                        if "msl_" in node.data[0].lower():
                            yaml_str += "    "+"loop:\n"
                            yaml_str += "      "+"count:\n"
                            yaml_str += "        "+"question: "+node.data[0]+"\n"
                            yaml_str += "        "+"multiValued: true\n"
                            yaml_str += "    "+"goto:"
                        else: 
                            yaml_str += "    "+"loop:\n      count:\n        question: "+node.data[0]+"\n    goto:"
                        gotos = list(node.goto_chain.values())[0]
                        gotos = gotos.strip('][').split(", ")
                        gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                        for i in range(len(gotos)):
                            yaml_str += "\n      - "+gotos[i]
                    else:
                        if "msl_" in node.data[0].lower():
                            yaml_str += "    "+"loop:\n"
                            yaml_str += "      "+"count:\n"
                            yaml_str += "        "+"question: "+node.data[0]+"\n"
                            yaml_str += "        "+"multiValued: true\n"
                            yaml_str += "    "+"conditionalGoto:"
                        else:
                            yaml_str += "    "+"loop:\n      count:\n        question: "+node.data[0]+"\n    conditionalGoto:"
                        for key in node.goto_chain.keys():
                            if ('==' in key or '!=' in key or '>' in key or '<' in key or '<=' in key or '>=' in key or 'includes' in key):
                                conditional_goto_str = self.write_conditional_goto(key)
                                yaml_str += conditional_goto_str
                                yaml_str += "\n        goto:"
                                gotos = node.goto_chain[key].strip('][').split(", ")
                                gotos = [x for x in gotos if not any(sub in x for sub in ('_form', 'section_', 'LIN_', 'loop:'))]
                                #print('LOOPS: ', gotos)
                                for i in range(1, len(gotos)):
                                    yaml_str += "\n          - "+gotos[i]
                else:
                    print('node.goto_chain is empty')
            except:
                logging.error('COULD NOT WRITE QUESTION "'+node.data[0]+'" TO NAVIGATION FILE')
        elif node.type.lower() == 'connector':
            #print("Processing Connector node...")
            qnode= self.search(node.data[0], dict_first=True, type=['process', 'predefined process', 'preparation'])
            self.populate_goto_chains_util(root=qnode)
            self.preorderTraversal(qnode,self.write_node_v3)
            # print('Questions: ', qnode.as_list())
            self.write_node_v3(qnode)
            #print(yaml_str)

        #print("Generated YAML:", yaml_str)
        self.nav_file.write(yaml_str)
        return yaml_str



    
    def write_filter_results_v2(self, filter_list):
        filter_results_str = ''
        #print('FILTER LIST:', filter_list)
        # split_list_test = filter_list.strip('][').split(", ")
        # print('Split Test:', split_list_test)
        filter_str = ' '.join(filter_list)
        #print("FILTER NODE:", filter_str)
        count_or = filter_str.lower().count('or')
        count_and = filter_str.lower().count('and')
        # print('Number of "and"s ==', count_and)
        # print('Number of "or"s ==', count_or)
        if 'and' in filter_str and 'or' not in filter_str:
            outer_op = 'and'
            inner_op = None
        elif 'or' in filter_str and 'and' not in filter_str:
            outer_op = 'or'
            inner_op = None
        elif 'or' in filter_str and 'and' in filter_str and (count_or > count_and):
            outer_op = 'or'
            inner_op = 'and'
        elif 'or' in filter_str and 'and' in filter_str and (count_or < count_and):
            outer_op = 'and'
            inner_op = 'or'
        else:
            outer_op = None
            inner_op = None
        if inner_op != None:
            if inner_op == 'or':
                #print("Outer operation:", outer_op)
                #print("Inner operation", inner_op)
                nest = filter_str.split(outer_op) 
                #print("Here Split NEST, ", nest)
                outer_nest = list(filter(lambda cond: 'or' not in cond, nest))
                outer_nest = [x.strip() for x in outer_nest]
                inner_nest = list(filter(lambda cond: 'or' in cond, nest))
                #print("LIST FOR UPPER CONDITIONAL:", outer_nest)
                inner_nest_str = ' '.join(inner_nest)
                inner_nest = re.split(r'\bor\b', inner_nest_str) 
                inner_nest = [x.strip() for x in inner_nest]
                #print("LIST FOR LOWER CONDITIONAL:", inner_nest)
            else: 
                #print("Outer operation:", outer_op)
                #print("Inner operation", inner_op)
                nest = filter_str.split(outer_op) 
                #print("Here Split NEST, ", nest)
                outer_nest = list(filter(lambda cond: 'and' not in cond, nest))
                outer_nest = [x.strip() for x in outer_nest]
                inner_nest = list(filter(lambda cond: 'and' in cond, nest))
                #print("LIST FOR UPPER CONDITIONAL:", outer_nest)
                inner_nest_str = ' '.join(inner_nest)
                inner_nest = re.split(r'\band\b', inner_nest_str) 
                inner_nest = [x.strip() for x in inner_nest]
                #print("LIST FOR LOWER CONDITIONAL:", inner_nest)

            filter_results_str += "\n        operation: "+outer_op
            filter_results_str += "\n        args:"
            filter_results_str += "\n          - operation: "+inner_op
            filter_results_str += "\n            args:"
            inner_str = ' '.join(inner_nest)
            outer_str = ' '.join(outer_nest)
            if 'not' in inner_str:
                for expression in inner_nest:
                    if 'not' in expression:
                        expression = expression.replace('not','')
                        filter_results_str += "\n              - operation: not"
                        filter_results_str += "\n                args:"
                        #print('HEAVY:', expression)
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += "\n                  - operation: "+operator+""
                                filter_results_str += "\n                    args:"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += "\n                      - self: "+fetch

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += "\n                      - "+value+""
                                else:
                                    filter_results_str += "\n                      - '"+value+"'"
                            else:
                                continue
                    else:
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += "\n              - operation: "+operator+""
                                filter_results_str += "\n                args:"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += "\n                  - self: "+fetch

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += "\n                  - "+value+""
                                else:
                                    filter_results_str += "\n                  - '"+value+"'"
                            else:
                                continue
            if 'not' in outer_str:
                for expression in outer_nest:
                    if 'not' in expression:
                        expression = expression.replace('not','')
                        filter_results_str += "\n          - operation: not"
                        filter_results_str += "\n            args:"
                        #print('HEAVY:', expression)
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += "\n              - operation: '"+operator+"'"
                                filter_results_str += "\n                args:"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += "\n                  - self: "+fetch

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += "\n                  - "+value+""
                                else:
                                    filter_results_str += "\n                  - '"+value+"'"
                            else:
                                continue
                    else:
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += "\n          - operation: "+operator+""
                                filter_results_str += "\n            args:"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += "\n              - self: "+fetch

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += "\n              - "+value+""
                                else:
                                    filter_results_str += "\n              - '"+value+"'"
                            else:
                                continue
            else:   
                for expression in inner_nest:
                    for operator in op.filter_ops:
                        if operator in expression:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            filter_results_str += "\n              - operation: '"+operator+"'"
                            filter_results_str += "\n                args:"
                            # Extracting the context and value from the condition expression
                            fetch, value = expression_list[0], expression_list[1]
                            fetch = fetch.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if fetch in op.self_ops:
                                filter_results_str += "\n                  - self: "+fetch

                            # Adding the value as a string or number based on the content
                            if value.isdigit():
                                filter_results_str += "\n                  - "+value+""
                            else:
                                filter_results_str += "\n                  - '"+value+"'"
                        else:
                            continue    
                for expression in outer_nest:           
                    for operator in op.filter_ops:
                        if operator in expression:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            filter_results_str += "\n          - operation: '"+operator+"'"
                            filter_results_str += "\n            args:"
                            # Extracting the context and value from the condition expression
                            fetch, value = expression_list[0], expression_list[1]
                            fetch = fetch.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if fetch in op.self_ops:
                                filter_results_str += "\n              - self: "+fetch

                            # Adding the value as a string or number based on the content
                            if value.isdigit():
                                filter_results_str += "\n              - "+value+""
                            else:
                                filter_results_str += "\n              - '"+value+"'"
                        else:
                            continue
        elif outer_op != None: 
            filter_results_str += "\n        operation: "+outer_op
            filter_results_str += "\n        args:"
            #print("Outer operation:", outer_op)
            args_list_nav = filter_str.split(outer_op)
            args_list_nav = [x.strip() for x in args_list_nav]
            #print("SHOW ME THE LIST:", args_list_nav)
            args_str = ' '.join(args_list_nav)
            if 'not' in args_str:
                #print('HERE:', args_str)
                for expression in args_list_nav:
                    if 'not' in expression:
                        expression = expression.replace('not','')
                        filter_results_str += "\n          - operation: not"
                        filter_results_str += "\n            args:"
                        #print('HEAVY:', expression)
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += "\n              - operation: "+operator+""
                                filter_results_str += "\n                args:"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += "\n                  - self: "+fetch

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += "\n                  - "+value+""
                                else:
                                    filter_results_str += "\n                  - '"+value+"'"
                            else:
                                continue
                    else:
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += "\n          - operation: "+operator+""
                                filter_results_str += "\n            args:"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += "\n              - self: "+fetch

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += "\n              - "+value+""
                                else:
                                    filter_results_str += "\n              - '"+value+"'"
                            else:
                                continue
            else:
                for expression in args_list_nav:
                    for operator in op.filter_ops:
                        if operator in expression:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            filter_results_str += "\n          - operation: "+operator+""
                            filter_results_str += "\n            args:"
                            # Extracting the context and value from the condition expression
                            fetch, value = expression_list[0], expression_list[1]
                            fetch = fetch.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if fetch in op.self_ops:
                                filter_results_str += "\n              - self: "+fetch

                            # Adding the value as a string or number based on the content
                            if value.isdigit():
                                filter_results_str += "\n              - "+value+""
                            else:
                                filter_results_str += "\n              - '"+value+"'"
                        else:
                            continue
        else:
            if 'not' in filter_str:
                filter_results_str += "\n        operation: not"
                filter_results_str += "\n        args:"
                args_list_nav = filter_str.replace('not','')
                args_list_nav = args_list_nav.split('filter_ops')
                args_list_nav = [x.strip() for x in args_list_nav]
                for expression in args_list_nav:
                    for operator in op.filter_ops:
                        if operator in expression:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            filter_results_str += "\n          - operation: "+operator+""
                            filter_results_str += "\n            args:"
                            # Extracting the context and value from the condition expression
                            fetch, value = expression_list[0], expression_list[1]
                            fetch = fetch.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if fetch in op.self_ops:
                                filter_results_str += "\n              - self: "+fetch

                            # Adding the value as a string or number based on the content
                            if value.isdigit():
                                filter_results_str += "\n              - "+value+""
                            else:
                                filter_results_str += "\n              - '"+value+"'"
                        else:
                            continue
            else:
                args_list_nav = filter_str.split('filter_ops')
                args_list_nav = [x.strip() for x in args_list_nav]
                for expression in args_list_nav:
                    for operator in op.filter_ops:
                        if operator in expression:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            filter_results_str += "\n        operation: "+operator+""
                            filter_results_str += "\n        args:"
                            # Extracting the context and value from the condition expression
                            fetch, value = expression_list[0], expression_list[1]
                            fetch = fetch.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if fetch in op.self_ops:
                                filter_results_str += "\n          - self: "+fetch

                            # Adding the value as a string or number based on the content
                            if value.isdigit():
                                filter_results_str += "\n          - "+value+""
                            else:
                                filter_results_str += "\n          - '"+value+"'"
                        else:
                            continue

                    
        #print("filterResults:", filter_results_str)
        return filter_results_str                                             

    def write_filter_results_v3(self, filter_list, left_margin=14):
        filter_results_str = ''
        #print('FILTER LIST:', filter_list)
        # split_list_test = filter_list.strip('][').split(", ")
        # print('Split Test:', split_list_test)
        filter_str = ' '.join(filter_list)
        #print("FILTER NODE:", filter_str)
        count_or = filter_str.lower().count('or')
        count_and = filter_str.lower().count('and')
        # print('Number of "and"s ==', count_and)
        # print('Number of "or"s ==', count_or)
        if 'and' in filter_str and 'or' not in filter_str:
            outer_op = 'and'
            inner_op = None
        elif 'or' in filter_str and 'and' not in filter_str:
            outer_op = 'or'
            inner_op = None
        elif 'or' in filter_str and 'and' in filter_str and (count_or > count_and):
            outer_op = 'or'
            inner_op = 'and'
        elif 'or' in filter_str and 'and' in filter_str and (count_or < count_and):
            outer_op = 'and'
            inner_op = 'or'
        else:
            outer_op = None
            inner_op = None
        if inner_op != None:
            if inner_op == 'or':
                #print("Outer operation:", outer_op)
                #print("Inner operation", inner_op)
                nest = filter_str.split(outer_op) 
                #print("Here Split NEST, ", nest)
                outer_nest = list(filter(lambda cond: 'or' not in cond, nest))
                outer_nest = [x.strip() for x in outer_nest]
                inner_nest = list(filter(lambda cond: 'or' in cond, nest))
                #print("LIST FOR UPPER CONDITIONAL:", outer_nest)
                inner_nest_str = ' '.join(inner_nest)
                inner_nest = re.split(r'\bor\b', inner_nest_str) 
                inner_nest = [x.strip() for x in inner_nest]
                #print("LIST FOR LOWER CONDITIONAL:", inner_nest)
            else: 
                #print("Outer operation:", outer_op)
                #print("Inner operation", inner_op)
                nest = filter_str.split(outer_op) 
                #print("Here Split NEST, ", nest)
                outer_nest = list(filter(lambda cond: 'and' not in cond, nest))
                outer_nest = [x.strip() for x in outer_nest]
                inner_nest = list(filter(lambda cond: 'and' in cond, nest))
                #print("LIST FOR UPPER CONDITIONAL:", outer_nest)
                inner_nest_str = ' '.join(inner_nest)
                inner_nest = re.split(r'\band\b', inner_nest_str) 
                inner_nest = [x.strip() for x in inner_nest]
                #print("LIST FOR LOWER CONDITIONAL:", inner_nest)
                
            filter_results_str += self.spaces(left_margin)+"operation: "+outer_op+"\n"
            filter_results_str += self.spaces(left_margin)+"args:\n"
            filter_results_str += self.spaces(left_margin+2)+"- operation: "+inner_op+"\n"
            filter_results_str += self.spaces(left_margin+4)+"args:\n"
            inner_str = ' '.join(inner_nest)
            outer_str = ' '.join(outer_nest)
            if 'not' in inner_str:
                for expression in inner_nest:
                    if 'not' in expression:
                        expression = expression.replace('not','')
                        filter_results_str += self.spaces(left_margin+6)+"- operation: not\n"
                        filter_results_str += self.spaces(left_margin+8)+"args:\n"
                        #print('HEAVY:', expression)
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += self.spaces(left_margin+10)+"- operation: "+operator+"\n"
                                filter_results_str += self.spaces(left_margin+12)+"args:\n"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += self.spaces(left_margin+14)+"- self: "+fetch+"\n"

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += self.spaces(left_margin+14)+"- "+value+"\n"
                                else:
                                    filter_results_str += self.spaces(left_margin+14)+"- '"+value+"'\n"
                            else:
                                continue
                    else:
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += self.spaces(left_margin+6)+"- operation: "+operator+"\n"
                                filter_results_str += self.spaces(left_margin+8)+"args:\n"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += self.spaces(left_margin+10)+"- self: "+fetch+'\n'

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += self.spaces(left_margin+10)+"- "+value+"\n"
                                else:
                                    filter_results_str += self.spaces(left_margin+10)+"- '"+value+"'\n"
                            else:
                                continue
            if 'not' in outer_str:
                for expression in outer_nest:
                    if 'not' in expression:
                        expression = expression.replace('not','')
                        filter_results_str += self.spaces(left_margin+2)+"- operation: not\n"
                        filter_results_str += self.spaces(left_margin+4)+"args:\n"
                        #print('HEAVY:', expression)
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += self.spaces(left_margin+6)+"- operation: '"+operator+"'\n"
                                filter_results_str += self.spaces(left_margin+8)+"args:\n"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += self.spaces(left_margin+10)+"- self: "+fetch+"\n"

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += self.spaces(left_margin+10)+"- "+value+"\n"
                                else:
                                    filter_results_str += self.spaces(left_margin+10)+"- '"+value+"'\n"
                            else:
                                continue
                    else:
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += self.spaces(left_margin+2)+"- operation: "+operator+"\n"
                                filter_results_str += self.spaces(left_margin+4)+"args:\n"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += self.spaces(left_margin+6)+"- self: "+fetch+"\n"

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += self.spaces(left_margin+6)+"- "+value+"\n"
                                else:
                                    filter_results_str += self.spaces(left_margin+6)+"- '"+value+"'\n"
                            else:
                                continue
            else:   
                for expression in inner_nest:
                    for operator in op.filter_ops:
                        if operator in expression:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            filter_results_str += self.spaces(left_margin+6)+"- operation: '"+operator+"'\n"
                            filter_results_str += self.spaces(left_margin+8)+"args:\n"
                            # Extracting the context and value from the condition expression
                            fetch, value = expression_list[0], expression_list[1]
                            fetch = fetch.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if fetch in op.self_ops:
                                filter_results_str += self.spaces(left_margin+10)+"- self: "+fetch+"\n"

                            # Adding the value as a string or number based on the content
                            if value.isdigit():
                                filter_results_str += self.spaces(left_margin+10)+"- "+value+"\n"
                            else:
                                filter_results_str += self.spaces(left_margin+10)+"- '"+value+"'\n"
                        else:
                            continue    
                for expression in outer_nest:           
                    for operator in op.filter_ops:
                        if operator in expression:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            filter_results_str += self.spaces(left_margin+2)+"- operation: '"+operator+"'\n"
                            filter_results_str += self.spaces(left_margin+4)+"args:\n"
                            # Extracting the context and value from the condition expression
                            fetch, value = expression_list[0], expression_list[1]
                            fetch = fetch.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if fetch in op.self_ops:
                                filter_results_str += self.spaces(left_margin+6)+"- self: "+fetch+"\n"

                            # Adding the value as a string or number based on the content
                            if value.isdigit():
                                filter_results_str += self.spaces(left_margin+6)+"- "+value+"\n"
                            else:
                                filter_results_str += self.spaces(left_margin+6)+"- '"+value+"'\n"
                        else:
                            continue
        elif outer_op != None: 
            filter_results_str += self.spaces(left_margin)+"operation: "+outer_op+"\n"
            filter_results_str += self.spaces(left_margin)+"args:\n"
            #print("Outer operation:", outer_op)
            args_list_nav = filter_str.split(outer_op)
            args_list_nav = [x.strip() for x in args_list_nav]
            #print("SHOW ME THE LIST:", args_list_nav)
            args_str = ' '.join(args_list_nav)
            if 'not' in args_str:
                #print('HERE:', args_str)
                for expression in args_list_nav:
                    if 'not' in expression:
                        expression = expression.replace('not','')
                        filter_results_str += self.spaces(left_margin+2)+"- operation: not\n"
                        filter_results_str += self.spaces(left_margin+4)+"args:\n"
                        #print('HEAVY:', expression)
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += self.spaces(left_margin+6)+"- operation: "+operator+"\n"
                                filter_results_str += self.spaces(left_margin+8)+"args:\n"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += self.spaces(left_margin+10)+"- self: "+fetch+"\n"

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += self.spaces(left_margin+10)+"- "+value+"\n"
                                else:
                                    filter_results_str += self.spaces(left_margin+10)+"- '"+value+"'\n"
                            else:
                                continue
                    else:
                        for operator in op.filter_ops:
                            if operator in expression:
                                expression_list = expression.split(operator)
                                expression_list = [x.strip() for x in expression_list]
                                #print("Expression list:", expression_list)
                                #print("Operator:", operator)
                                filter_results_str += self.spaces(left_margin+2)+"- operation: "+operator+"\n"
                                filter_results_str += self.spaces(left_margin+4)+"args:\n"
                                # Extracting the context and value from the condition expression
                                fetch, value = expression_list[0], expression_list[1]
                                fetch = fetch.strip()
                                value = value.strip()
                                # Building the context or question based on the node type
                                if fetch in op.self_ops:
                                    filter_results_str += self.spaces(left_margin+6)+"- self: "+fetch+"\n"

                                # Adding the value as a string or number based on the content
                                if value.isdigit():
                                    filter_results_str += self.spaces(left_margin+6)+"- "+value+"\n"
                                else:
                                    filter_results_str += self.spaces(left_margin+6)+"- '"+value+"'\n"
                            else:
                                continue
            else:
                for expression in args_list_nav:
                    for operator in op.filter_ops:
                        if operator in expression:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            filter_results_str += self.spaces(left_margin+4)+"- operation: "+operator+"\n"
                            filter_results_str += self.spaces(left_margin+6)+"args:\n"
                            # Extracting the context and value from the condition expression
                            fetch, value = expression_list[0], expression_list[1]
                            fetch = fetch.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if fetch in op.self_ops:
                                filter_results_str += self.spaces(left_margin+8)+"- self: "+fetch+"\n"

                            # Adding the value as a string or number based on the content
                            if value.isdigit():
                                filter_results_str += self.spaces(left_margin+8)+"- "+value+"\n"
                            else:
                                filter_results_str += self.spaces(left_margin+8)+"- '"+value+"'\n"
                        else:
                            continue
        else:
            if 'not' in filter_str:
                filter_results_str += self.spaces(left_margin+4)+"operation: not\n"
                filter_results_str += self.spaces(left_margin+6)+"args:\n"
                args_list_nav = filter_str.replace('not','')
                args_list_nav = args_list_nav.split('filter_ops')
                args_list_nav = [x.strip() for x in args_list_nav]
                for expression in args_list_nav:
                    for operator in op.filter_ops:
                        if operator in expression:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            filter_results_str += self.spaces(left_margin+8)+"- operation: "+operator+"\n"
                            filter_results_str += self.spaces(left_margin+10)+"args:\n"
                            # Extracting the context and value from the condition expression
                            fetch, value = expression_list[0], expression_list[1]
                            fetch = fetch.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if fetch in op.self_ops:
                                filter_results_str += self.spaces(left_margin+12)+"- self: "+fetch+'\n'

                            # Adding the value as a string or number based on the content
                            if value.isdigit():
                                filter_results_str += self.spaces(left_margin+12)+"- "+value+"\n"
                            else:
                                filter_results_str += self.spaces(left_margin+12)+"- '"+value+"'\n"
                        else:
                            continue
            else:
                args_list_nav = filter_str.split('filter_ops')
                args_list_nav = [x.strip() for x in args_list_nav]
                for expression in args_list_nav:
                    for operator in op.filter_ops:
                        if operator in expression:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            filter_results_str += self.spaces(left_margin)+"operation: "+operator+"\n"
                            filter_results_str += self.spaces(left_margin)+"args:\n"
                            # Extracting the context and value from the condition expression
                            fetch, value = expression_list[0], expression_list[1]
                            fetch = fetch.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if fetch in op.self_ops:
                                filter_results_str += self.spaces(left_margin+2)+"- self: "+fetch+'\n'

                            # Adding the value as a string or number based on the content
                            if value.isdigit():
                                filter_results_str += self.spaces(left_margin+2)+"- "+value+"\n"
                            else:
                                filter_results_str += self.spaces(left_margin+2)+"- '"+value+"'\n"
                        else:
                            continue

                    
        #print("filterResults:", filter_results_str)
        return filter_results_str 

    def write_conditional_goto(self, dec_key):
        cond_goto_str = ''
        #print("DECSION KEYS:", dec_key)
        and_pattern = r'&&'
        or_pattern = r'\|\|'  # Escape the pipe symbol

        # 2. Check for the existence of the symbols
        has_and = re.search(and_pattern, dec_key)
        has_or = re.search(or_pattern, dec_key)

        outer_op = None
        inner_op = None

        if has_and and not has_or:
            outer_op = 'and'  # Use the symbol
            inner_op = None
        elif has_or and not has_and:
            outer_op = 'or' # Use the symbol
            inner_op = None
        elif has_or and has_and:
            # Assuming AND is always the outer operator in nested logic
            outer_op = 'and'
            inner_op = 'or'
        else:
            outer_op = None
            inner_op = None

        if inner_op != None:
            #print("Outer operation:", outer_op)
            #print("Inner operation", inner_op)
            nest = re.split(and_pattern, dec_key) 
            
            # ... (your filter logic remains the same, but it looks for '||' now)
            outer_nest = list(filter(lambda cond: '||' not in cond, nest))
            outer_nest = [x.strip() for x in outer_nest]
            inner_nest = list(filter(lambda cond: '||' in cond, nest))
            
            inner_nest_str = ' '.join(inner_nest)
            # Now, split the inner_nest using the OR symbol pattern
            inner_nest = re.split(or_pattern, inner_nest_str) 
            inner_nest = [x.strip() for x in inner_nest]
            #print("LIST FOR LOWER CONDITIONAL:", inner_nest)

            cond_goto_str += "\n      - operation: "+outer_op
            cond_goto_str += "\n        args:"
            cond_goto_str += "\n          - operation: "+inner_op
            cond_goto_str += "\n            args:"
            for expression in inner_nest:
                for operator in op.logical_ops:
                    if operator in expression:
                        if operator == 'includes':
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            cond_goto_str += "\n              - operation: '"+operator+"'"
                            cond_goto_str += "\n                args:"
                            # Extracting the context and value from the condition expression
                            context, value = expression_list[0], expression_list[1]
                            context = context.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            cond_goto_str += "\n                  - question: "+context
                            cond_goto_str += "\n                    multiValued: true"
                            cond_goto_str += "\n              - "+value
                            cond_goto_str += "\n                  multiple: true"
                        else:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            cond_goto_str += "\n              - operation: '"+operator+"'"
                            cond_goto_str += "\n                args:"
                            # Extracting the context and value from the condition expression
                            context, value = expression_list[0], expression_list[1]
                            context = context.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if context in op.context_variables:
                                cond_goto_str += "\n                  - context: "+context
                            else:
                                cond_goto_str += "\n                  - question: "+context

                            # Adding the value as a string or number based on the content
                            if value.isdigit() and context not in op.context_variables:
                                cond_goto_str += "\n                    type: number"
                                cond_goto_str += "\n                  - "+value+""
                            elif value.isdigit() and context in op.context_variables:
                                cond_goto_str += "\n                  - "+value+""
                            else:
                                cond_goto_str += "\n                  - '"+value+"'"
                    else:
                        continue
            for expression in outer_nest:
                for operator in op.logical_ops:
                    if operator in expression:
                        if operator == 'includes':
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            cond_goto_str += "\n          - operation: '"+operator+"'"
                            cond_goto_str += "\n            args:"
                            # Extracting the context and value from the condition expression
                            context, value = expression_list[0], expression_list[1]
                            context = context.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            cond_goto_str += "\n              - question: "+context
                            cond_goto_str += "\n                multiValued: true"
                            cond_goto_str += "\n              - "+value
                            cond_goto_str += "\n            multiple: true"
                        else:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            cond_goto_str += "\n          - operation: '"+operator+"'"
                            cond_goto_str += "\n            args:"
                            # Extracting the context and value from the condition expression
                            context, value = expression_list[0], expression_list[1]
                            context = context.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if context in op.context_variables:
                                cond_goto_str += "\n              - context: "+context
                            else:
                                cond_goto_str += "\n              - question: "+context

                            # Adding the value as a string or number based on the content
                            if value.isdigit() and context not in op.context_variables:
                                cond_goto_str += "\n                type: number"
                                cond_goto_str += "\n              - "+value+""
                            elif value.isdigit() and context in op.context_variables:
                                cond_goto_str += "\n              - "+value+""
                            else:
                                cond_goto_str += "\n              - '"+value+"'"
                    else:
                        continue
        elif outer_op != None: 
            #print("Outer operation:", outer_op)
            #print('What happened to the decsion key:', dec_key)
            split_pattern = and_pattern if outer_op == '&&' else or_pattern
            
            # Use re.split with the pattern instead of the word-based split
            args_list_nav = re.split(split_pattern, dec_key)
            args_list_nav = [x.strip() for x in args_list_nav]
            #print("SHOW ME THE LIST:", args_list_nav)
            cond_goto_str += "\n      - operation: "+outer_op
            cond_goto_str += "\n        args:"
            for expression in args_list_nav:
                for operator in op.logical_ops:
                    if operator in expression:
                        if operator == 'includes':
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            cond_goto_str += "\n          - operation: '"+operator+"'"
                            cond_goto_str += "\n            args:"
                            # Extracting the context and value from the condition expression
                            context, value = expression_list[0], expression_list[1]
                            context = context.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            cond_goto_str += "\n              - question: "+context
                            cond_goto_str += "\n                multiValued: true"
                            cond_goto_str += "\n              - "+value
                            cond_goto_str += "\n            multiple: true"
                        else:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            cond_goto_str += "\n          - operation: '"+operator+"'"
                            cond_goto_str += "\n            args:"
                            # Extracting the context and value from the condition expression
                            context, value = expression_list[0], expression_list[1]
                            context = context.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if context in op.context_variables:
                                cond_goto_str += "\n              - context: "+context
                            else:
                                cond_goto_str += "\n              - question: "+context

                            # Adding the value as a string or number based on the content
                            if value.isdigit() and context not in op.context_variables:
                                cond_goto_str += "\n                type: number"
                                cond_goto_str += "\n              - "+value+""
                            elif value.isdigit() and context in op.context_variables:
                                cond_goto_str += "\n              - "+value+""
                            else:
                                cond_goto_str += "\n              - '"+value+"'"
                    else:
                        continue
        else:
            args_list_nav = dec_key.split('op.logical_ops')
            args_list_nav = [x.strip() for x in args_list_nav]
            #print("Show me list:", args_list_nav)
            for expression in args_list_nav:
                for operator in op.logical_ops:
                    if operator in expression:
                        if operator == 'includes':
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            cond_goto_str += "\n      - operation: '"+operator+"'"
                            cond_goto_str += "\n        args:"
                            # Extracting the context and value from the condition expression
                            context, value = expression_list[0], expression_list[1]
                            context = context.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            cond_goto_str += "\n          - question: "+context
                            cond_goto_str += "\n            multiValued: true"
                            cond_goto_str += "\n          - "+value
                            cond_goto_str += "\n        multiple: true"
                        else:
                            expression_list = expression.split(operator)
                            expression_list = [x.strip() for x in expression_list]
                            #print("Expression list:", expression_list)
                            #print("Operator:", operator)
                            cond_goto_str += "\n      - operation: '"+operator+"'"
                            cond_goto_str += "\n        args:"
                            # Extracting the context and value from the condition expression
                            context, value = expression_list[0], expression_list[1]
                            context = context.strip()
                            value = value.strip()
                            # Building the context or question based on the node type
                            if context in op.context_variables:
                                cond_goto_str += "\n          - context: "+context
                            else:
                                cond_goto_str += "\n          - question: "+context

                            # Adding the value as a string or number based on the content
                            if value.isdigit() and context not in op.context_variables:
                                cond_goto_str += "\n            type: number"
                                cond_goto_str += "\n          - "+value+""
                            elif value.isdigit() and context in op.context_variables:
                                cond_goto_str += "\n          - "+value+""
                            else:
                                cond_goto_str += "\n          - '"+value+"'"
        #print("Conditionalgoto:", cond_goto_str)
        return cond_goto_str
                        

    def spaces(self,num_spaces):
        ans=''
        for i in range(num_spaces):
            ans+=' '
        return ans
    
    def get_operation_string(self,op_list, left_margin=6, in_nav=False, nested=False):
        op_str=''
        offset=0
        if nested:
            nested_spaces=2
        else:
            nested_spaces=0
            
        if in_nav:
            #print(op_list)
            if op_list[0] == 'ABS' or len(op_list) == 3:
                #print('winter')
                op_str+=self.spaces(left_margin)+"operation: '"+op_list[0].lower()+"'\n"
                op_str+=self.spaces(left_margin)+'args:\n'
                for i, arg in enumerate(op_list[1:]):
                    if offset>1 and not nested:
                        offset-=1
                        continue
                    if arg not in op.ops:
                        if isinstance(arg, str) and arg.replace('.', '', 1).isnumeric():
                            op_str+=self.spaces(left_margin+2)+'- '+arg+'\n'
                        # elif arg.startswith('{') and arg.endswith('}'):
                        #     parts = arg[1:-1].split()  # Remove curly braces and split by spaces
                        #     if len(parts) == 3 and parts[1] == 'loop_index':
                        #         op_str += self.spaces(left_margin+2) + '- question: ' + parts[0] + '\n'
                        #         op_str += self.spaces(left_margin+4) + 'attribute: loop_index\n'
                        elif isinstance(arg,str) and '_' in arg:
                            op_str+=self.spaces(left_margin+2)+'- question: '+arg+'\n'
                            if "num_" in arg:
                                op_str+=self.spaces(left_margin+2)+'  type: number\n'
                        #elif isinstance(arg,str) and '"' in arg:
                            #op_str += self.spaces(left_margin + 4) + '- context: ' + arg.strip('"') + '\n'
                            #op_str += self.spaces(left_margin + 4) + '- - \'' + arg.split()[-1] + '\'\n'
                        else:
                            # print(f'COULD NOT WRITE {arg}')
                            logging.error(f'COULD NOT WRITE {arg}')
                    else:
                        inner_oplist=[arg]
                        offset=2
                        while i+offset<len(op_list) and not(op_list[i+offset]in op.ops):
                            inner_oplist.append(op_list[i+offset])
                            offset+=1
                        op_str+= self.get_operation_string(inner_oplist, left_margin=left_margin+2, in_nav=False, nested=True)
            else:
                print('new expression')
                if op_list[-4] == 'ABS':
                    expression_in = op_list[-4:]
                    expression_outer = op_list[:-4]
                    print('exression in: ', expression_in)
                    print('expression out: ', expression_outer)
                    if len(expression_outer) == 3:
                        op_str+=self.spaces(left_margin)+"operation: '"+expression_outer[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin)+'args:\n'
                        op_str+=self.spaces(left_margin+2)+"- operation: '"+expression_outer[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin+2)+'  args:\n'
                        op_str+=self.spaces(left_margin+6)+"- operation: '"+expression_in[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin+6)+'  args:\n'
                        op_str+=self.spaces(left_margin+8)+"- operation: '"+expression_in[1].lower()+"'\n"
                        op_str+=self.spaces(left_margin+8)+'  args:\n'
                        op_str+=self.spaces(left_margin+12)+"- question: "+expression_in[2].lower()+"\n"
                        op_str+=self.spaces(left_margin+12)+'  type: number\n'
                        op_str+=self.spaces(left_margin+12)+"- question: "+expression_in[3].lower()+"\n"
                        op_str+=self.spaces(left_margin+12)+'  type: number\n'
                        if expression_outer[1].isdigit():
                            op_str+=self.spaces(left_margin+6)+"- "+expression_outer[1]
                        else:
                            op_str+=self.spaces(left_margin+6)+"- question: "+expression_outer[1].lower()+"\n"
                            op_str+=self.spaces(left_margin+6)+'  type: number\n'
                        if expression_outer[2].isdigit():
                            op_str+=self.spaces(left_margin+2)+"- "+expression_outer[2]
                        else:
                            op_str+=self.spaces(left_margin+2)+"- question: "+expression_outer[2].lower()+"\n"
                            op_str+=self.spaces(left_margin+2)+'  type: number\n'
                    elif len(expression_outer) > 3:
                        op_str+=self.spaces(left_margin)+"operation: '"+expression_outer[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin)+'args:\n'
                        op_str+=self.spaces(left_margin+2)+"- operation: '"+expression_outer[2].lower()+"'\n"
                        op_str+=self.spaces(left_margin+2)+'  args:\n'
                        op_str+=self.spaces(left_margin+6)+"- operation: '"+expression_in[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin+6)+'  args:\n'
                        op_str+=self.spaces(left_margin+8)+"- operation: '"+expression_in[1].lower()+"'\n"
                        op_str+=self.spaces(left_margin+8)+'  args:\n'
                        op_str+=self.spaces(left_margin+12)+"- question: "+expression_in[2].lower()+"\n"
                        op_str+=self.spaces(left_margin+12)+'  type: number\n'
                        op_str+=self.spaces(left_margin+12)+"- question: "+expression_in[3].lower()+"\n"
                        op_str+=self.spaces(left_margin+12)+'  type: number\n'
                        if expression_outer[3].isdigit():
                            op_str+=self.spaces(left_margin+6)+"- "+expression_outer[3]
                        else:
                            op_str+=self.spaces(left_margin+6)+"- question: "+expression_outer[3].lower()+"\n"
                            op_str+=self.spaces(left_margin+6)+'  type: number\n'
                        if expression_outer[1].isdigit():
                            op_str+=self.spaces(left_margin+2)+"- "+expression_outer[1]
                        else:
                            op_str+=self.spaces(left_margin+2)+"- question: "+expression_outer[1].lower()+"\n"
                            op_str+=self.spaces(left_margin+2)+'  type: number\n'
                elif op_list[0] == 'CEIL' and len(op_list) > 4: 
                    print(op_list)
                    op_str+=self.spaces(left_margin)+"operation: '"+op_list[0].lower()+"'\n"
                    op_str+=self.spaces(left_margin)+'args:\n'
                    op_str+=self.spaces(left_margin+2)+"- operation: '"+op_list[1].lower()+"'\n"
                    op_str+=self.spaces(left_margin+2)+'  args:\n'
                    op_str+=self.spaces(left_margin+6)+"- operation: '"+op_list[4].lower()+"'\n"
                    op_str+=self.spaces(left_margin+6)+'  args:\n'
                    op_str+=self.spaces(left_margin+10)+"- operation: '"+op_list[2].lower()+"'\n"
                    op_str+=self.spaces(left_margin+10)+'  args:\n'
                    op_str+=self.spaces(left_margin+14)+"- question: "+op_list[-4].lower()+"\n"
                    op_str+=self.spaces(left_margin+14)+'  type: number\n'
                    op_str+=self.spaces(left_margin+14)+"- question: "+op_list[-1].lower()+"\n"
                    op_str+=self.spaces(left_margin+14)+'  type: number\n'
                    if op_list[-2].isdigit():
                        op_str+=self.spaces(left_margin+10)+"- "+op_list[-2]+"\n"
                    else:
                        op_str+=self.spaces(left_margin+10)+"- question: "+op_list[-2].lower()+"\n"
                        op_str+=self.spaces(left_margin+10)+'  type: number\n'
                elif op_list[0] == 'CEIL' and len(op_list) == 4: 
                    print(op_list)
                    op_str+=self.spaces(left_margin)+"operation: '"+op_list[0].lower()+"'\n"
                    op_str+=self.spaces(left_margin)+'args:\n'
                    op_str+=self.spaces(left_margin+2)+"- operation: '"+op_list[1].lower()+"'\n"
                    op_str+=self.spaces(left_margin+2)+'  args:\n'
                    if op_list[2].isdigit():
                        op_str+=self.spaces(left_margin+6)+"- "+op_list[2]+"\n"
                    else:
                        op_str+=self.spaces(left_margin+6)+"- question: "+op_list[2].lower()+"\n"
                        op_str+=self.spaces(left_margin+6)+'  type: number\n'
                    if op_list[3].isdigit():
                        op_str+=self.spaces(left_margin+6)+"- "+op_list[3]+"\n"
                    else:
                        op_str+=self.spaces(left_margin+6)+"- question: "+op_list[3].lower()+"\n"
                        op_str+=self.spaces(left_margin+6)+'  type: number\n'

                elif op_list[-4] != 'ABS': 
                    #print('intention')
                    op_list.remove('ABS')
                    op_list.insert(-3, 'ABS')
                    print("moved list: ", op_list)
                    expression_in = op_list[-4:]
                    expression_outer = op_list[:-4]
                    print('exression in: ', expression_in)
                    print('expression out: ', expression_outer)
                    if len(expression_outer) == 2:
                        op_str+=self.spaces(left_margin)+"operation: '"+expression_outer[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin)+'args:\n'
                        op_str+=self.spaces(left_margin+2)+"- operation: '"+expression_in[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin+2)+'  args:\n'
                        op_str+=self.spaces(left_margin+6)+"- operation: '"+expression_in[1].lower()+"'\n"
                        op_str+=self.spaces(left_margin+6)+'  args:\n'
                        op_str+=self.spaces(left_margin+10)+"- question: "+expression_in[2].lower()+"\n"
                        op_str+=self.spaces(left_margin+10)+'  type: number\n'
                        op_str+=self.spaces(left_margin+10)+"- question: "+expression_in[3].lower()+"\n"
                        op_str+=self.spaces(left_margin+10)+'  type: number\n'
                        if expression_outer[1].isdigit():
                            op_str+=self.spaces(left_margin+2)+"- "+expression_outer[1]
                        else:
                            op_str+=self.spaces(left_margin+2)+"- question: "+expression_outer[1].lower()+"\n"
                            op_str+=self.spaces(left_margin+2)+'  type: number\n'
                    elif len(expression_outer) == 3:
                        op_str+=self.spaces(left_margin)+"operation: '"+expression_outer[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin)+'args:\n'
                        op_str+=self.spaces(left_margin+2)+"- operation: '"+expression_outer[1].lower()+"'\n"
                        op_str+=self.spaces(left_margin+2)+'  args:\n'
                        op_str+=self.spaces(left_margin+6)+"- operation: '"+expression_in[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin+6)+'  args:\n'
                        op_str+=self.spaces(left_margin+8)+"- operation: '"+expression_in[1].lower()+"'\n"
                        op_str+=self.spaces(left_margin+8)+'  args:\n'
                        op_str+=self.spaces(left_margin+12)+"- question: "+expression_in[2].lower()+"\n"
                        op_str+=self.spaces(left_margin+12)+'  type: number\n'
                        op_str+=self.spaces(left_margin+12)+"- question: "+expression_in[3].lower()+"\n"
                        op_str+=self.spaces(left_margin+12)+'  type: number\n'
                        if expression_outer[2].isdigit():
                            op_str+=self.spaces(left_margin+2)+"- "+expression_outer[2]
                        else:
                            op_str+=self.spaces(left_margin+2)+"- question: "+expression_outer[2].lower()+"\n"
                            op_str+=self.spaces(left_margin+2)+'  type: number\n'
                    elif len(expression_outer) == 4:
                        op_str+=self.spaces(left_margin)+"operation: '"+expression_outer[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin)+'args:\n'
                        op_str+=self.spaces(left_margin+2)+"- operation: '"+expression_outer[2].lower()+"'\n"
                        op_str+=self.spaces(left_margin+2)+'  args:\n'
                        op_str+=self.spaces(left_margin+6)+"- operation: '"+expression_in[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin+6)+'  args:\n'
                        op_str+=self.spaces(left_margin+8)+"- operation: '"+expression_in[1].lower()+"'\n"
                        op_str+=self.spaces(left_margin+8)+'  args:\n'
                        op_str+=self.spaces(left_margin+12)+"- question: "+expression_in[2].lower()+"\n"
                        op_str+=self.spaces(left_margin+12)+'  type: number\n'
                        op_str+=self.spaces(left_margin+12)+"- question: "+expression_in[3].lower()+"\n"
                        op_str+=self.spaces(left_margin+12)+'  type: number\n'
                        if expression_outer[3].isdigit():
                            op_str+=self.spaces(left_margin+6)+"- "+expression_outer[3]
                        else:
                            op_str+=self.spaces(left_margin+6)+"- question: "+expression_outer[3].lower()+"\n"
                            op_str+=self.spaces(left_margin+6)+'  type: number\n'
                        if expression_outer[1].isdigit():
                            op_str+=self.spaces(left_margin+2)+"- "+expression_outer[1]
                        else:
                            op_str+=self.spaces(left_margin+2)+"- question: "+expression_outer[1].lower()+"\n"
                            op_str+=self.spaces(left_margin+2)+'  type: number\n'
                    elif len(expression_outer) > 4:
                        op_str+=self.spaces(left_margin)+"operation: '"+expression_outer[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin)+'args:\n'
                        op_str+=self.spaces(left_margin+2)+"- operation: '"+expression_outer[2].lower()+"'\n"
                        op_str+=self.spaces(left_margin+2)+'  args:\n'
                        op_str+=self.spaces(left_margin+6)+"- operation: '"+expression_outer[3].lower()+"'\n"
                        op_str+=self.spaces(left_margin+6)+'  args:\n'
                        op_str+=self.spaces(left_margin+8)+"- operation: '"+expression_in[0].lower()+"'\n"
                        op_str+=self.spaces(left_margin+8)+'  args:\n'
                        op_str+=self.spaces(left_margin+10)+"- operation: '"+expression_in[1].lower()+"'\n"
                        op_str+=self.spaces(left_margin+10)+'  args:\n'
                        op_str+=self.spaces(left_margin+14)+"- question: "+expression_in[2].lower()+"\n"
                        op_str+=self.spaces(left_margin+14)+'  type: number\n'
                        op_str+=self.spaces(left_margin+14)+"- question: "+expression_in[3].lower()+"\n"
                        op_str+=self.spaces(left_margin+14)+'  type: number\n'
                        if expression_outer[4].isdigit():
                            op_str+=self.spaces(left_margin+6)+"- "+expression_outer[4]
                        else:
                            op_str+=self.spaces(left_margin+6)+"- question: "+expression_outer[4].lower()+"\n"
                            op_str+=self.spaces(left_margin+6)+'  type: number\n'
                        if expression_outer[1].isdigit():
                            op_str+=self.spaces(left_margin+2)+"- "+expression_outer[1]
                        else:
                            op_str+=self.spaces(left_margin+2)+"- question: "+expression_outer[1].lower()+"\n"
                            op_str+=self.spaces(left_margin+2)+'  type: number\n'
                        

        else:
            #print("op_list: ", op_list)
            for i in range(0, len(op_list), 3):
                #print('What is the list here:', op_list)
                op_str += self.spaces(left_margin) + "- operation: '" + op_list[i].lower() + "'\n"
                op_str += self.spaces(left_margin + 2) + 'args:\n'
                if any(op in op_list[1] for op in op.arithmetic_ops):
                    op_pattern = '|'.join(re.escape(op) for op in op.arithmetic_ops)
                    used_ops = re.findall(op_pattern, op_list[1])
                    split_result = re.split(op_pattern, op_list[1])
                    op_str += self.spaces(left_margin + 4 + nested_spaces) + "- operation: '" + used_ops[0] + "'\n"
                    op_str += self.spaces(left_margin + 4 + nested_spaces) + '  args:''\n'
                    op_str += self.spaces(left_margin + 6 + nested_spaces) + '  - question: '+split_result[0]+'\n'
                    op_str += self.spaces(left_margin + 8 + nested_spaces) + '  type: number\n'
                    op_str += self.spaces(left_margin + 6 + nested_spaces) + '  - question: '+split_result[1]+'\n'
                    op_str += self.spaces(left_margin + 8 + nested_spaces) + '  type: number\n'
                else:
                    op_str += self.spaces(left_margin + 4 + nested_spaces) + '- question: ' + op_list[i + 1].strip() + '\n'
                    op_str += self.spaces(left_margin + 4 + nested_spaces) + '  type: number\n'
                if 'num' in (op_list[2]):  
                    op_str += self.spaces(left_margin + 4 + nested_spaces) + '- question: ' + op_list[i + 2].strip() + '\n'
                    op_str += self.spaces(left_margin + 4 + nested_spaces) + '  type: number\n'
                else:
                    op_str += self.spaces(left_margin + 4 + nested_spaces) + '- ' + op_list[i + 2] + '\n'
                #print('op_str', op_str)

        return op_str

    def stringify_cwi(self, unit):
        unit_str=''
        try:
            unit_info=self.cwis[unit]
            #Watch out of '_' in choice_ answers list.
            left_margin=4
            if unit == 'UNIT_CODE' and len(unit_info)>1:
                #print(unit, unit_info)
                for_in = []

                for defn in unit_info:
                    attr_dict = defn[0]
                    if 'for' in attr_dict:
                        for_in.append(defn)  
                for i in for_in:
                    unit_info.remove(i)  
                #print(unit, 'give me new list: ', for_in)
                #print(unit_info)
                if unit_info:
                    unit_str += "  - name: "+unit+"\n"
                    unit_str += self.spaces(left_margin) + "definitions:\n"
                    #unit_str += self.spaces(left_margin + 2) + "- attributes:\n"

                    for defn in unit_info:
                        attr_dict = defn[0]

                        unit_str += self.spaces(left_margin + 2) + "- attributes:\n"
                        for attr in attr_dict:
                            value = attr_dict[attr]
                            # Special handling for 'quantity' when it's numeric
                            if attr == 'notes':
                                unit_str+=self.spaces(left_margin+6)+attr+":"
                                unit_str+="\n"+self.spaces(left_margin+8)+"- content:\n"
                                unit_str+=self.spaces(left_margin+12)+"question: "+attr_dict[attr]+"\n"
                                unit_str+=self.spaces(left_margin+12)+"optional: true\n"
                            elif isinstance(value, int):
                                unit_str += self.spaces(left_margin + 6) + attr + ": " + str(value) + "\n"
                            elif 'true' and 'false' in attr_dict[attr]:
                                unit_str+=self.spaces(left_margin+6)+attr+":"
                                cond_exp_list = attr_dict[attr]
                                spl_cond_exp = cond_exp_list.split(' ')
                                spl_cond_exp = ['NOT IN' if op == 'NOTIN' else op for op in spl_cond_exp]
                                spl_cond_exp.remove('true')
                                spl_cond_exp.remove('false')
                                if sum(op in spl_cond_exp for op in op.arithmetic_ops) >= 2:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[2]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'false':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[-2]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-3]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-1]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[3:-3]
                                elif any(op in spl_cond_exp[4:] for op in op.arithmetic_ops) and sum(op in spl_cond_exp for op in op.arithmetic_ops) == 1:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'false':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[-2]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-3]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-1]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-3]
                                elif any(op in spl_cond_exp[:3] for op in op.arithmetic_ops) and sum(op in spl_cond_exp for op in op.arithmetic_ops) == 1:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'true':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[2]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                    spl_cond_exp = spl_cond_exp[3:-1]
                                elif spl_cond_exp[0].startswith("ABS"):
                                    true_cond = op.expression_to_prefix(spl_cond_exp[0])
                                    if len(true_cond) == 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+true_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+true_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+true_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+true_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number"
                                    elif len(true_cond) > 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: '"+true_cond[0]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: "+true_cond[1].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- operation: '"+true_cond[3]+"'\n"
                                        unit_str+=self.spaces(left_margin+18)+"args:\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+true_cond[4]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+true_cond[5]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+true_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number"
                                    if spl_cond_exp[-1].startswith("ABS"):
                                        false_cond = op.expression_to_prefix(spl_cond_exp[-1])
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+false_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+false_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                    else:
                                        #print('printed here', true_cond)
                                        if 'num_' in spl_cond_exp[-1]:
                                            unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                            unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[-1]+"\n"
                                        else:
                                            unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]

                                elif spl_cond_exp[-1].startswith("ABS"):
                                    if 'num_' in spl_cond_exp[0]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[0]+""
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+""
                                    false_cond = op.expression_to_prefix(spl_cond_exp[-1])
                                    if len(true_cond) == 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+false_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+false_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                    elif len(true_cond) > 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: '"+false_cond[0]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: "+false_cond[1].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- operation: '"+false_cond[3]+"'\n"
                                        unit_str+=self.spaces(left_margin+18)+"args:\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+false_cond[4]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+false_cond[5]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]
                                else:
                                    if 'num_' in spl_cond_exp[0]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[0]+""
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+""
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[-1]+"\n"
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]

                                # unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+"\n"
                                # unit_str+=self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                # spl_cond_exp = spl_cond_exp[1:-1]
                                #print(spl_cond_exp)
                                #print(len(spl_cond_exp))
                                unit_str+=self.spaces(left_margin+8)+"condition: \n"
                                if 'or' in spl_cond_exp or 'and' in spl_cond_exp:
                                    if 'and' in spl_cond_exp:
                                        outer_op = 'and'
                                    elif 'or' in spl_cond_exp:
                                        outer_op = 'or'
                                    else:
                                        continue
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+outer_op+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:""\n"
                                    spl_cond_exp = ' '.join(spl_cond_exp)
                                    args_list = re.split(r'\b' + outer_op + r'\b', spl_cond_exp)
                                    for expression in args_list:
                                        for operator in op.logical_ops:
                                            if operator in expression:
                                                expression_list = expression.split(operator)
                                                expression_list = [x.strip() for x in expression_list]
                                                unit_str += self.spaces(left_margin+12)+"- operation: '"+operator.lower()+"'\n"
                                                unit_str += self.spaces(left_margin+12)+"  args:\n"
                                                # Extracting the context and value from the condition expression
                                                if expression_list[0] in op.context_variables:
                                                    unit_str+=self.spaces(left_margin+14)+"  - context: "+expression_list[0]+"\n"
                                                    expression_list.remove(expression_list[0])
                                                    expression_list = ' '.join(expression_list)
                                                    #print(expression_list)
                                                    expression_list = expression_list.split(' ')
                                                    if [operator == 'IN' 
                                                        or operator == 'NOT IN' 
                                                        or operator == 'in' 
                                                        or operator == 'not in']:
                                                        unit_str+=self.spaces(left_margin+14)+"  - - '"+expression_list[0]+"'\n"
                                                        if len(expression_list) >= 2:
                                                            for x in expression_list[1:]:
                                                                variable = x.strip('][').split(", ")
                                                                for i in range(len(variable)):
                                                                    unit_str+=self.spaces(left_margin+14)+"    - '"+variable[i]+"'\n"
                                                    else:
                                                        unit_str+=self.spaces(left_margin+14)+"  - "+expression_list[0]+"\n"
                                                else:
                                                    question_id, value = expression_list[0], expression_list[1]
                                                    question_id = question_id.strip()
                                                    value = value.strip()
                                                    # Building the context or question based on the node type
                                                    unit_str += self.spaces(left_margin+14)+"  - question: "+question_id+"\n"
                                                    # Adding the value as a string or number based on the content
                                                    if value.isdigit():
                                                        unit_str += self.spaces(left_margin+14)+"  - "+value+"\n"
                                                        unit_str += self.spaces(left_margin+16)+'  type: number\n'
                                                    else:
                                                        unit_str += self.spaces(left_margin+14)+"  - '"+value+"'\n"
                                else:
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1].lower()+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:""\n"
                                    if spl_cond_exp[0] in op.context_variables:
                                        unit_str+=self.spaces(left_margin+12)+"- context: "+spl_cond_exp[0]+"\n"
                                        #print(spl_cond_exp[1])
                                        if (spl_cond_exp[1] == 'IN' 
                                            or spl_cond_exp[1] == 'NOT IN' 
                                            or spl_cond_exp[1] == 'in' 
                                            or spl_cond_exp[1] == 'not in'):
                                            unit_str+=self.spaces(left_margin+12)+"- - '"+spl_cond_exp[2]+"'\n"
                                            if len(spl_cond_exp) >= 4:
                                                for x in spl_cond_exp[3:]:
                                                    variable = x.strip('][').split(", ")
                                                    for i in range(len(variable)):
                                                        unit_str+=self.spaces(left_margin+10)+"  - '"+variable[i]+"'\n"
                                        else:
                                            unit_str+=self.spaces(left_margin+12)+"- '"+spl_cond_exp[2]+"'\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n" 
                                        if spl_cond_exp[2].isdigit():
                                            unit_str+=self.spaces(left_margin+14)+"type: number""\n"
                                            unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                        else:
                                            unit_str+=self.spaces(left_margin+12)+"- '"+spl_cond_exp[2]+"'\n"
                            elif isinstance(value, str) and re.match(r"^[a-zA-Z1-9_]+$", value):
                                if 'msl_' in value:
                                    unit_str += self.spaces(left_margin + 6) + attr + ":\n"
                                    unit_str += self.spaces(left_margin + 8) + "operation: index\n"
                                    unit_str += self.spaces(left_margin + 8) + "args:\n"
                                    unit_str += self.spaces(left_margin + 10) + "- question: " + value + "\n"
                                    unit_str += self.spaces(left_margin + 10) + "- context: index\n"
                                else:
                                # This attribute's value should be nested under 'question'
                                    unit_str += self.spaces(left_margin + 6) + attr + ":\n"
                                    unit_str += self.spaces(left_margin + 8) + "question: " + value + "\n"
                            elif isinstance(value, str):
                                # This attribute's value is a direct string
                                unit_str += self.spaces(left_margin + 6) + attr + ": " + value + "\n"
                            elif isinstance(value, list):
                                # Handling list values
                                unit_str += self.spaces(left_margin + 6) + attr + ":\n" + self.get_operation_string(value, left_margin=left_margin + 8, in_nav=True)
                            else:
                                logging.error(f'Could not write {str(unit_info)} for {unit}')

                        cond_dict=defn[1] 
                        if cond_dict:
                            #print(cond_dict)
                            unit_str+=self.spaces(left_margin+4)+"conditions:\n"
                            for cond in cond_dict:
                                if isinstance(cond_dict[cond],str):
                                    if 'choice_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                        unit_str+=self.spaces(left_margin+8)+"answer: '"+cond_dict[cond]+"'\n"
                                    elif 'yn_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                        unit_str+=self.spaces(left_margin+8)+"answer: '"+cond_dict[cond]+"'\n"
                                    elif 'num_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: '=='""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: "+cond+"\n"
                                        unit_str+=self.spaces(left_margin+12)+"type: number""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                    elif 'multi_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: 'in'""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: "+cond+"\n"
                                    elif 'msl_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: '=='""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: index\n"
                                        unit_str+=self.spaces(left_margin+12)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+14)+"- question: "+cond+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"- context: index\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                # elif isinstance(cond_dict[cond],str):
                                #     unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                #     unit_str+=self.spaces(left_margin+8)+"attribute: '"+cond_dict[cond]+"'\n"
                                # elif isinstance(cond_dict[cond],str):
                                #     unit_str += self.spaces(left_margin + 6) + '- context: ' + cond + '\n'
                                    #unit_str += self.spaces(left_margin + 6) + '- - \'' + cond_dict[cond] + '\'\n'
                                elif isinstance(cond_dict[cond],list):
                                    unit_str+=self.get_operation_string(cond_dict[cond], left_margin=left_margin+6, in_nav=False)
                                else:
                                    # print(f'Could not write {str(unit_info)}')
                                    logging.error(f'Could not write {str(unit_info)} for {unit}')
                if for_in:
                    previous_for_value = set() 

                    for i in for_in:
                        attr_dict = i[0]
                        for attr in attr_dict:
                            value = attr_dict[attr]
                            if attr == 'for':
                                if value in previous_for_value:
                                    continue  # Skip if we've already processed this attribute value
                                previous_for_value.add(value)  # Mark this value as seen

                                unit_str += "  - name: " + unit + "\n"
                                unit_str += self.spaces(left_margin) + attr + ":\n"
                                unit_str += self.spaces(left_margin + 2) + "question: " + value + "\n"
                                unit_str += self.spaces(left_margin) + "definitions:\n"
                        del attr_dict['for']
                        unit_str += self.spaces(left_margin + 2) + "- attributes:\n"

                        for attr in attr_dict:
                            value = attr_dict[attr]
                            
                            # Special handling for 'quantity' when it's numeric
                            if isinstance(value, int):
                                unit_str += self.spaces(left_margin + 6) + attr + ": " + str(value) + "\n"
                            elif 'true' and 'false' in attr_dict[attr]:
                                unit_str+=self.spaces(left_margin+6)+attr+":"
                                cond_exp_list = attr_dict[attr]
                                spl_cond_exp = cond_exp_list.split(' ')
                                spl_cond_exp = ['NOT IN' if op == 'NOTIN' else op for op in spl_cond_exp]
                                spl_cond_exp.remove('true')
                                spl_cond_exp.remove('false')
                                if sum(op in spl_cond_exp for op in op.arithmetic_ops) >= 2:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[2]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'false':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[-2]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-3]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-1]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[3:-3]
                                elif any(op in spl_cond_exp[4:] for op in op.arithmetic_ops) and sum(op in spl_cond_exp for op in op.arithmetic_ops) == 1:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'false':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[-2]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-3]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-1]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-3]
                                elif any(op in spl_cond_exp[:3] for op in op.arithmetic_ops) and sum(op in spl_cond_exp for op in op.arithmetic_ops) == 1:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'true':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[2]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                    spl_cond_exp = spl_cond_exp[3:-1]
                                elif spl_cond_exp[0].startswith("ABS"):
                                    true_cond = op.expression_to_prefix(spl_cond_exp[0])
                                    if len(true_cond) == 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+true_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+true_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+true_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+true_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number"
                                    elif len(true_cond) > 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: '"+true_cond[0]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: "+true_cond[1].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- operation: '"+true_cond[3]+"'\n"
                                        unit_str+=self.spaces(left_margin+18)+"args:\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+true_cond[4]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+true_cond[5]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+true_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number"
                                    if spl_cond_exp[-1].startswith("ABS"):
                                        false_cond = op.expression_to_prefix(spl_cond_exp[-1])
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+false_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+false_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                    else:
                                        #print('printed here', true_cond)
                                        if 'num_' in spl_cond_exp[-1]:
                                            unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                            unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[-1]+"\n"
                                        else:
                                            unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]

                                elif spl_cond_exp[-1].startswith("ABS"):
                                    if 'num_' in spl_cond_exp[0]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[0]+""
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+""
                                    false_cond = op.expression_to_prefix(spl_cond_exp[-1])
                                    if len(true_cond) == 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+false_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+false_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                    elif len(true_cond) > 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: '"+false_cond[0]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: "+false_cond[1].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- operation: '"+false_cond[3]+"'\n"
                                        unit_str+=self.spaces(left_margin+18)+"args:\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+false_cond[4]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+false_cond[5]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]
                                else:
                                    if 'num_' in spl_cond_exp[0]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[0]+""
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+""
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[-1]+"\n"
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]
                                #print(spl_cond_exp)
                                #print(len(spl_cond_exp))
                                unit_str+=self.spaces(left_margin+8)+"condition: \n"
                                if 'or' in spl_cond_exp or 'and' in spl_cond_exp:
                                    if 'and' in spl_cond_exp:
                                        outer_op = 'and'
                                    elif 'or' in spl_cond_exp:
                                        outer_op = 'or'
                                    else:
                                        continue
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+outer_op+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:""\n"
                                    spl_cond_exp = ' '.join(spl_cond_exp)
                                    args_list = re.split(r'\b' + outer_op + r'\b', spl_cond_exp)
                                    for expression in args_list:
                                        for operator in op.logical_ops:
                                            if operator in expression:
                                                expression_list = expression.split(operator)
                                                expression_list = [x.strip() for x in expression_list]
                                                unit_str += self.spaces(left_margin+12)+"- operation: '"+operator.lower()+"'\n"
                                                unit_str += self.spaces(left_margin+12)+"  args:\n"
                                                # Extracting the context and value from the condition expression
                                                if expression_list[0] in op.context_variables:
                                                    unit_str+=self.spaces(left_margin+14)+"  - context: "+expression_list[0]+"\n"
                                                    expression_list.remove(expression_list[0])
                                                    expression_list = ' '.join(expression_list)
                                                    #print(expression_list)
                                                    expression_list = expression_list.split(' ')
                                                    if [operator == 'IN' 
                                                        or operator == 'NOT IN' 
                                                        or operator == 'in' 
                                                        or operator == 'not in']:
                                                        unit_str+=self.spaces(left_margin+14)+"  - - '"+expression_list[0]+"'\n"
                                                        if len(expression_list) >= 2:
                                                            for x in expression_list[1:]:
                                                                variable = x.strip('][').split(", ")
                                                                for i in range(len(variable)):
                                                                    unit_str+=self.spaces(left_margin+14)+"    - '"+variable[i]+"'\n"
                                                    else:
                                                        unit_str+=self.spaces(left_margin+14)+"  - "+expression_list[0]+"\n"
                                                else:
                                                    question_id, value = expression_list[0], expression_list[1]
                                                    question_id = question_id.strip()
                                                    value = value.strip()
                                                    # Building the context or question based on the node type
                                                    unit_str += self.spaces(left_margin+14)+"  - question: "+question_id+"\n"
                                                    # Adding the value as a string or number based on the content
                                                    if value.isdigit():
                                                        unit_str += self.spaces(left_margin+14)+"  - "+value+"\n"
                                                        unit_str += self.spaces(left_margin+16)+'  type: number\n'
                                                    else:
                                                        unit_str += self.spaces(left_margin+14)+"  - '"+value+"'\n"
                                else:
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1].lower()+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:""\n"
                                    if spl_cond_exp[0] in op.context_variables:
                                        unit_str+=self.spaces(left_margin+12)+"- context: "+spl_cond_exp[0]+"\n"
                                        #print(spl_cond_exp[1])
                                        if [spl_cond_exp[1] == 'IN' 
                                            or spl_cond_exp[1] == 'NOT IN' 
                                            or spl_cond_exp[1] == 'in' 
                                            or spl_cond_exp[1] == 'not in']:
                                            unit_str+=self.spaces(left_margin+12)+"- - '"+spl_cond_exp[2]+"'\n"
                                            if len(spl_cond_exp) >= 4:
                                                for x in spl_cond_exp[3:]:
                                                    variable = x.strip('][').split(", ")
                                                    for i in range(len(variable)):
                                                        unit_str+=self.spaces(left_margin+10)+"  - '"+variable[i]+"'\n"
                                        else:
                                            unit_str+=self.spaces(left_margin+12)+"- '"+spl_cond_exp[2]+"'\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n" 
                                        if spl_cond_exp[2].isdigit():
                                            unit_str+=self.spaces(left_margin+14)+"type: number""\n"
                                            unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                        else:
                                            unit_str+=self.spaces(left_margin+12)+"- '"+spl_cond_exp[2]+"'\n"
                            elif isinstance(value, str) and re.match(r"^[a-zA-Z1-9_]+$", value):
                                # This attribute's value should be nested under 'question'
                                unit_str += self.spaces(left_margin + 6) + attr + ":\n"
                                unit_str += self.spaces(left_margin + 8) + "question: " + value + "\n"
                            elif isinstance(value, str):
                                # This attribute's value is a direct string
                                unit_str += self.spaces(left_margin + 6) + attr + ": " + value + "\n"
                            elif isinstance(value, list):
                                # Handling list values
                                unit_str += self.spaces(left_margin + 6) + attr + ":\n" + self.get_operation_string(value, left_margin=left_margin + 8, in_nav=True)
                            else:
                                logging.error(f'Could not write {str(unit_info)} for {unit}') 

                        cond_dict = i[1] 
                        if cond_dict:
                            unit_str+=self.spaces(left_margin+4)+"conditions:\n"
                            for cond in cond_dict:
                                if isinstance(cond_dict[cond],str):
                                    if 'choice_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                        unit_str+=self.spaces(left_margin+8)+"answer: '"+cond_dict[cond]+"'\n"
                                    elif 'yn_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                        unit_str+=self.spaces(left_margin+8)+"answer: '"+cond_dict[cond]+"'\n"
                                    elif 'num_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: '=='""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: "+cond+"\n"
                                        unit_str+=self.spaces(left_margin+12)+"type: number""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                    elif 'multi_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: 'in'""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: "+cond+"\n"
                                    elif 'msl_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: '=='""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: index\n"
                                        unit_str+=self.spaces(left_margin+12)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+14)+"- question: "+cond+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"- context: index\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                # elif isinstance(cond_dict[cond],str):
                                #     unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                #     unit_str+=self.spaces(left_margin+8)+"attribute: '"+cond_dict[cond]+"'\n"
                                # elif isinstance(cond_dict[cond],str):
                                #     unit_str += self.spaces(left_margin + 6) + '- context: ' + cond + '\n'
                                    #unit_str += self.spaces(left_margin + 6) + '- - \'' + cond_dict[cond] + '\'\n'
                                elif isinstance(cond_dict[cond],list):
                                    unit_str+=self.get_operation_string(cond_dict[cond], left_margin=left_margin+6, in_nav=False)
                                else:
                                    # print(f'Could not write {str(unit_info)}')
                                    logging.error(f'Could not write {str(unit_info)} for {unit}')



            elif len(unit_info)==1:
                attr_dict=unit_info[0][0] 
                #print(attr_dict)
                if 'for' in attr_dict: 
                    for attr in attr_dict:
                        value = attr_dict[attr]
                        if attr == 'for':
                            unit_str += "  - name: "+unit+"\n"
                            unit_str += self.spaces(left_margin) + attr + ":\n"
                            unit_str += self.spaces(left_margin + 2) + "question: " + value + "\n"
                    del attr_dict['for']
                else:
                    unit_str += "  - name: "+unit+"\n"

                unit_str+=self.spaces(left_margin)+"attributes:\n"
                for attr in attr_dict:
                    unit_str+=self.spaces(left_margin+2)+attr+":"
                    if attr == 'notes':
                        unit_str+="\n"+self.spaces(left_margin+4)+"- content:\n"
                        unit_str+=self.spaces(left_margin+8)+"question: "+attr_dict[attr]+"\n"
                        unit_str+=self.spaces(left_margin+8)+"optional: true\n"
                    else:
                        if isinstance(attr_dict[attr],str):
                            #print(attr_dict[attr])
                            #print(type(attr_dict[attr]))
                            if '_' in attr_dict[attr] and ('true' and 'false' not in attr_dict[attr]):
                                unit_str+="\n"+self.spaces(left_margin+4)+"question: "+attr_dict[attr]+"\n"
                            elif 'true' and 'false' in attr_dict[attr]:
                                cond_exp_list = attr_dict[attr]
                                spl_cond_exp = cond_exp_list.split(' ')
                                spl_cond_exp = ['NOT IN' if op == 'NOTIN' else op for op in spl_cond_exp]
                                spl_cond_exp.remove('true')
                                spl_cond_exp.remove('false')
                                #print(spl_cond_exp)

                                if sum(op in spl_cond_exp for op in op.arithmetic_ops) >= 2:
                                    unit_str+="\n"+self.spaces(left_margin+4)+"'true':\n"
                                    unit_str+=self.spaces(left_margin+6)+"operation: '"+spl_cond_exp[1]+"'\n"
                                    unit_str+=self.spaces(left_margin+6)+"args:\n"
                                    unit_str+=self.spaces(left_margin+8)+"- question: "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+10)+"type: number\n"
                                    if 'num_' in spl_cond_exp[2]:
                                        unit_str+=self.spaces(left_margin+8)+"- question: "+spl_cond_exp[2]+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+8)+"- "+spl_cond_exp[2]+"\n"
                                    unit_str+=self.spaces(left_margin+4)+"'false':\n"
                                    unit_str+=self.spaces(left_margin+6)+"operation: '"+spl_cond_exp[-2]+"'\n"
                                    unit_str+=self.spaces(left_margin+6)+"args:\n"
                                    unit_str+=self.spaces(left_margin+8)+"- question: "+spl_cond_exp[-3]+"\n"
                                    unit_str+=self.spaces(left_margin+10)+"type: number\n"
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+=self.spaces(left_margin+8)+"- question: "+spl_cond_exp[-1]+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+8)+"- "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[3:-3]
                                elif any(op in spl_cond_exp[4:] for op in op.arithmetic_ops) and sum(op in spl_cond_exp for op in op.arithmetic_ops) == 1:
                                    unit_str+="\n"+self.spaces(left_margin+4)+"'true': "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+4)+"'false':\n"
                                    unit_str+=self.spaces(left_margin+6)+"operation: '"+spl_cond_exp[-2]+"'\n"
                                    unit_str+=self.spaces(left_margin+6)+"args:\n"
                                    unit_str+=self.spaces(left_margin+8)+"- question: "+spl_cond_exp[-3]+"\n"
                                    unit_str+=self.spaces(left_margin+10)+"type: number\n"
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+=self.spaces(left_margin+8)+"- question: "+spl_cond_exp[-1]+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+8)+"- "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-3]
                                elif any(op in spl_cond_exp[:3] for op in op.arithmetic_ops) and sum(op in spl_cond_exp for op in op.arithmetic_ops) == 1:
                                    unit_str+="\n"+self.spaces(left_margin+4)+"'false': "+spl_cond_exp[-1]+"\n"
                                    unit_str+=self.spaces(left_margin+4)+"'true':\n"
                                    unit_str+=self.spaces(left_margin+6)+"operation: '"+spl_cond_exp[1]+"'\n"
                                    unit_str+=self.spaces(left_margin+6)+"args:\n"
                                    unit_str+=self.spaces(left_margin+8)+"- question: "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+10)+"type: number\n"
                                    if 'num_' in spl_cond_exp[2]:
                                        unit_str+=self.spaces(left_margin+8)+"- question: "+spl_cond_exp[2]+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+8)+"- "+spl_cond_exp[2]+"\n"
                                    spl_cond_exp = spl_cond_exp[3:-1]
                                elif spl_cond_exp[0].startswith("ABS"):
                                    true_cond = op.expression_to_prefix(spl_cond_exp[0])
                                    if len(true_cond) == 4:
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+6)+"operation: "+true_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+6)+"args:\n"
                                        unit_str+=self.spaces(left_margin+8)+"- operation: '"+true_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+true_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+true_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number"
                                    elif len(true_cond) > 4:
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+6)+"operation: '"+true_cond[0]+"'\n"
                                        unit_str+=self.spaces(left_margin+6)+"args:\n"
                                        unit_str+=self.spaces(left_margin+8)+"- operation: "+true_cond[1].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+true_cond[3]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+true_cond[4]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+true_cond[5]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+8)+"- question: "+true_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"type: number"
                                    if spl_cond_exp[-1].startswith("ABS"):
                                        false_cond = op.expression_to_prefix(spl_cond_exp[-1])
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+6)+"operation: "+false_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+6)+"args:\n"
                                        unit_str+=self.spaces(left_margin+8)+"- operation: '"+false_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+false_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        #print('printed here', true_cond)
                                        if 'num_' in spl_cond_exp[-1]:
                                            unit_str+="\n"+self.spaces(left_margin+4)+"'false':\n"
                                            unit_str+=self.spaces(left_margin+6)+"question: "+spl_cond_exp[-1]+"\n"
                                        else:
                                            unit_str+="\n"+self.spaces(left_margin+4)+"'false': "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]

                                elif spl_cond_exp[-1].startswith("ABS"):
                                    if 'num_' in spl_cond_exp[0]:
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+6)+"question: "+spl_cond_exp[0]+""
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'true': "+spl_cond_exp[0]+""
                                    false_cond = op.expression_to_prefix(spl_cond_exp[-1])
                                    if len(true_cond) == 4:
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+6)+"operation: "+false_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+6)+"args:\n"
                                        unit_str+=self.spaces(left_margin+8)+"- operation: '"+false_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+false_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    elif len(true_cond) > 4:
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+6)+"operation: '"+false_cond[0]+"'\n"
                                        unit_str+=self.spaces(left_margin+6)+"args:\n"
                                        unit_str+=self.spaces(left_margin+8)+"- operation: "+false_cond[1].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+false_cond[3]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[4]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[5]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+8)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"type: number\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]
                                else:
                                    if 'num_' in spl_cond_exp[0]:
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+6)+"question: "+spl_cond_exp[0]+""
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'true': "+spl_cond_exp[0]+""
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+6)+"question: "+spl_cond_exp[-1]+"\n"
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+4)+"'false': "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]
                                #print(spl_cond_exp)
                                #print(len(spl_cond_exp))
                                unit_str+=self.spaces(left_margin+4)+"condition: \n"
                                if 'or' in spl_cond_exp or 'and' in spl_cond_exp:
                                    if 'and' in spl_cond_exp:
                                        outer_op = 'and'
                                    elif 'or' in spl_cond_exp:
                                        outer_op = 'or'
                                    else:
                                        continue
                                    unit_str+=self.spaces(left_margin+6)+"operation: '"+outer_op+"'\n"
                                    unit_str+=self.spaces(left_margin+6)+"args:""\n"
                                    spl_cond_exp = ' '.join(spl_cond_exp)
                                    args_list = re.split(r'\b' + outer_op + r'\b', spl_cond_exp)
                                    for expression in args_list:
                                        for operator in op.logical_ops:
                                            if operator in expression:
                                                expression_list = expression.split(operator)
                                                expression_list = [x.strip() for x in expression_list]
                                                unit_str += self.spaces(left_margin+8)+"- operation: '"+operator.lower()+"'\n"
                                                unit_str += self.spaces(left_margin+8)+"  args:\n"
                                                # Extracting the context and value from the condition expression
                                                if expression_list[0] in op.context_variables:
                                                    unit_str+=self.spaces(left_margin+10)+"  - context: "+expression_list[0]+"\n"
                                                    expression_list.remove(expression_list[0])
                                                    expression_list = ' '.join(expression_list)
                                                    #print(expression_list)
                                                    expression_list = expression_list.split(' ')
                                                    if [operator == 'IN' 
                                                        or operator == 'NOT IN' 
                                                        or operator == 'in' 
                                                        or operator == 'not in']:
                                                        unit_str+=self.spaces(left_margin+10)+"  - - '"+expression_list[0]+"'\n"
                                                        if len(expression_list) >= 2:
                                                            for x in expression_list[1:]:
                                                                variable = x.strip('][').split(", ")
                                                                for i in range(len(variable)):
                                                                    unit_str+=self.spaces(left_margin+10)+"    - '"+variable[i]+"'\n"
                                                    else:
                                                        unit_str+=self.spaces(left_margin+10)+"  - "+expression_list[0]+"\n"
                                                else:
                                                    question_id, value = expression_list[0], expression_list[1]
                                                    question_id = question_id.strip()
                                                    value = value.strip()
                                                    # Building the context or question based on the node type
                                                    unit_str += self.spaces(left_margin+10)+"  - question: "+question_id+"\n"
                                                    # Adding the value as a string or number based on the content
                                                    if value.isdigit():
                                                        unit_str += self.spaces(left_margin+10)+"  - "+value+"\n"
                                                        unit_str += self.spaces(left_margin+12)+'  type: number\n'
                                                    else:
                                                        unit_str += self.spaces(left_margin+10)+"  - '"+value+"'\n"
                                else:
                                    unit_str+=self.spaces(left_margin+6)+"operation: '"+spl_cond_exp[1].lower()+"'\n"
                                    unit_str+=self.spaces(left_margin+6)+"args:""\n"
                                    if spl_cond_exp[0] in op.context_variables:
                                        unit_str+=self.spaces(left_margin+8)+"- context: "+spl_cond_exp[0]+"\n"
                                        #print(spl_cond_exp[1])
                                        if [spl_cond_exp[1] == 'IN' 
                                            or spl_cond_exp[1] == 'NOT IN' 
                                            or spl_cond_exp[1] == 'in' 
                                            or spl_cond_exp[1] == 'not in']:
                                            unit_str+=self.spaces(left_margin+8)+"- - '"+spl_cond_exp[2]+"'\n"
                                            if len(spl_cond_exp) >= 4:
                                                for x in spl_cond_exp[3:]:
                                                    variable = x.strip('][').split(", ")
                                                    for i in range(len(variable)):
                                                        unit_str+=self.spaces(left_margin+8)+"  - '"+variable[i]+"'\n"
                                        else:
                                            unit_str+=self.spaces(left_margin+8)+"- '"+spl_cond_exp[2]+"'\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+8)+"- question: "+spl_cond_exp[0]+"\n" 
                                        if spl_cond_exp[2].isdigit():
                                            unit_str+=self.spaces(left_margin+10)+"type: number""\n"
                                            unit_str+=self.spaces(left_margin+8)+"- "+spl_cond_exp[2]+"\n"
                                        else:
                                            unit_str+=self.spaces(left_margin+8)+"- '"+spl_cond_exp[2]+"'\n"
                                    
                            else:
                                unit_str+=" "+attr_dict[attr]+"\n"
                        elif isinstance(attr_dict[attr],list):
                            #print('here')
                            unit_str+="\n"+self.get_operation_string(attr_dict[attr], left_margin=left_margin+4, in_nav=True)
                        else:
                            logging.error(f'Could not write {str(unit_info)} for {unit}')
                    
                cond_dict=unit_info[0][1] 
                if cond_dict:
                    unit_str+=self.spaces(left_margin)+"conditions:\n"
                    for cond in cond_dict:
                        if isinstance(cond_dict[cond],str):
                            if 'choice_' in cond:
                                unit_str+=self.spaces(left_margin+2)+'- question: '+cond+"\n"
                                unit_str+=self.spaces(left_margin+4)+"answer: '"+cond_dict[cond]+"'\n"
                            elif 'yn_' in cond:
                                unit_str+=self.spaces(left_margin+2)+'- question: '+cond+"\n"
                                unit_str+=self.spaces(left_margin+4)+"answer: '"+cond_dict[cond]+"'\n"
                            elif 'num_' in cond:
                                unit_str+=self.spaces(left_margin+2)+"- operation: '=='""\n"
                                unit_str+=self.spaces(left_margin+4)+"args:""\n"
                                unit_str+=self.spaces(left_margin+6)+"- question: "+cond+"\n"
                                unit_str+=self.spaces(left_margin+8)+"type: number""\n"
                                unit_str+=self.spaces(left_margin+6)+"- "+cond_dict[cond]+"\n"
                            elif 'multi_' in cond:
                                unit_str+=self.spaces(left_margin+2)+"- operation: 'in'""\n"
                                unit_str+=self.spaces(left_margin+4)+"args:""\n"
                                unit_str+=self.spaces(left_margin+6)+"- "+cond_dict[cond]+"\n"
                                unit_str+=self.spaces(left_margin+6)+"- question: "+cond+"\n"
                            elif 'msl_' in cond:
                                unit_str+=self.spaces(left_margin+2)+"- operation: '=='""\n"
                                unit_str+=self.spaces(left_margin+4)+"args:""\n"
                                unit_str+=self.spaces(left_margin+6)+"- question: index\n"
                                unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                unit_str+=self.spaces(left_margin+12)+"- question: "+cond+"\n"
                                unit_str+=self.spaces(left_margin+12)+"- context: index\n"
                                unit_str+=self.spaces(left_margin+6)+"- "+cond_dict[cond]+"\n"
                        # elif isinstance(cond_dict[cond],str):
                        #     unit_str+=self.spaces(left_margin+2)+'- question: '+cond+"\n"
                        #     unit_str+=self.spaces(left_margin+4)+"attribute: '"+cond_dict[cond]+"'\n"
                        # elif isinstance(cond_dict[cond],str):
                        #     unit_str += self.spaces(left_margin + 6) + '- context: ' + cond + '\n'
                            #unit_str += self.spaces(left_margin + 6) + '- - \'' + cond_dict[cond] + '\'\n'
                        elif isinstance(cond_dict[cond],list):
                            unit_str+=self.get_operation_string(cond_dict[cond], left_margin=left_margin+2, in_nav=False)
                        else:
                            logging.error(f'Could not write {str(unit_info)} for {unit}')
                    
            # elif len(unit_info)>1:
            #     unit_str+=self.spaces(left_margin)+"definitions:\n"
            #     for defn in unit_info:
            #         unit_str+=self.spaces(left_margin+2)+"- attributes:\n"
            #         attr_dict=defn[0]
            #         for attr in attr_dict:
            #             #unit_str+=self.spaces(left_margin+6)+attr+":\n"
            #             if isinstance(attr_dict[attr], str):
            #                 unit_str += self.spaces(left_margin+6) + attr + ": '" + attr_dict[attr] + "'\n"
            #             elif isinstance(attr_dict[attr], list):
            #                 unit_str += self.spaces(left_margin+6) + attr + ":\n" + self.get_operation_string(attr_dict[attr], left_margin=left_margin+8, in_nav=True)
            #             else:
            #                 logging.error(f'Could not write {str(unit_info)} for {unit}')
            elif len(unit_info) > 1 and unit != 'UNIT_CODE':
                #print('pretty winning: ', unit, unit_info,' the first dictionary: ' ,unit_info[0][0])
                               
                for_in = []

                for defn in unit_info:
                    attr_dict = defn[0]
                    if 'for' in attr_dict:
                        for_in.append(defn)  
                for i in for_in:
                    unit_info.remove(i)  
                #print(unit, 'give me new list: ', for_in)
                #print(unit)
                #print(unit_info)
                if unit_info:
                    unit_str += "  - name: "+unit+"\n"
                    unit_str += self.spaces(left_margin) + "definitions:\n"
                    #unit_str += self.spaces(left_margin + 2) + "- attributes:\n"

                    for defn in unit_info:
                        attr_dict = defn[0]

                        unit_str += self.spaces(left_margin + 2) + "- attributes:\n"

                        for attr in attr_dict:
                            value = attr_dict[attr]
                            # Special handling for 'quantity' when it's numeric
                            if attr == 'notes':
                                unit_str+=self.spaces(left_margin+6)+attr+":"
                                unit_str+="\n"+self.spaces(left_margin+8)+"- content:\n"
                                unit_str+=self.spaces(left_margin+12)+"question: "+attr_dict[attr]+"\n"
                                unit_str+=self.spaces(left_margin+12)+"optional: true\n"
                            elif isinstance(value, int):
                                unit_str += self.spaces(left_margin + 6) + attr + ": " + str(value) + "\n"
                                #print('read as number')
                            elif 'true' and 'false' in attr_dict[attr]:
                                unit_str+=self.spaces(left_margin+6)+attr+":"
                                cond_exp_list = attr_dict[attr]
                                spl_cond_exp = cond_exp_list.split(' ')
                                spl_cond_exp = ['NOT IN' if op == 'NOTIN' else op for op in spl_cond_exp]
                                spl_cond_exp.remove('true')
                                spl_cond_exp.remove('false')
                                if sum(op in spl_cond_exp for op in op.arithmetic_ops) >= 2:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[2]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'false':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[-2]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-3]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-1]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[3:-3]
                                elif any(op in spl_cond_exp[4:] for op in op.arithmetic_ops) and sum(op in spl_cond_exp for op in op.arithmetic_ops) == 1:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'false':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[-2]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-3]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-1]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-3]
                                elif any(op in spl_cond_exp[:3] for op in op.arithmetic_ops) and sum(op in spl_cond_exp for op in op.arithmetic_ops) == 1:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'true':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[2]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                    spl_cond_exp = spl_cond_exp[3:-1]
                                elif spl_cond_exp[0].startswith("ABS"):
                                    true_cond = op.expression_to_prefix(spl_cond_exp[0])
                                    if len(true_cond) == 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+true_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+true_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+true_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+true_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number"
                                    elif len(true_cond) > 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: '"+true_cond[0]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: "+true_cond[1].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- operation: '"+true_cond[3]+"'\n"
                                        unit_str+=self.spaces(left_margin+18)+"args:\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+true_cond[4]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+true_cond[5]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+true_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number"
                                    if spl_cond_exp[-1].startswith("ABS"):
                                        false_cond = op.expression_to_prefix(spl_cond_exp[-1])
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+false_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+false_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                    else:
                                        #print('printed here', true_cond)
                                        if 'num_' in spl_cond_exp[-1]:
                                            unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                            unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[-1]+"\n"
                                        else:
                                            unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]

                                elif spl_cond_exp[-1].startswith("ABS"):
                                    if 'num_' in spl_cond_exp[0]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[0]+""
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+""
                                    false_cond = op.expression_to_prefix(spl_cond_exp[-1])
                                    if len(true_cond) == 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+false_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+false_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                    elif len(true_cond) > 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: '"+false_cond[0]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: "+false_cond[1].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- operation: '"+false_cond[3]+"'\n"
                                        unit_str+=self.spaces(left_margin+18)+"args:\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+false_cond[4]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+false_cond[5]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]
                                else:
                                    if 'num_' in spl_cond_exp[0]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[0]+""
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+""
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[-1]+"\n"
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]
                                #print(spl_cond_exp)
                                #print(len(spl_cond_exp))
                                unit_str+=self.spaces(left_margin+8)+"condition: \n"
                                if 'or' in spl_cond_exp or 'and' in spl_cond_exp:
                                    if 'and' in spl_cond_exp:
                                        outer_op = 'and'
                                    elif 'or' in spl_cond_exp:
                                        outer_op = 'or'
                                    else:
                                        continue
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+outer_op+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:""\n"
                                    spl_cond_exp = ' '.join(spl_cond_exp)
                                    args_list = re.split(r'\b' + outer_op + r'\b', spl_cond_exp)
                                    for expression in args_list:
                                        for operator in op.logical_ops:
                                            if operator in expression:
                                                expression_list = expression.split(operator)
                                                expression_list = [x.strip() for x in expression_list]
                                                unit_str += self.spaces(left_margin+12)+"- operation: '"+operator.lower()+"'\n"
                                                unit_str += self.spaces(left_margin+12)+"  args:\n"
                                                # Extracting the context and value from the condition expression
                                                if expression_list[0] in op.context_variables:
                                                    unit_str+=self.spaces(left_margin+14)+"  - context: "+expression_list[0]+"\n"
                                                    expression_list.remove(expression_list[0])
                                                    expression_list = ' '.join(expression_list)
                                                    #print(expression_list)
                                                    expression_list = expression_list.split(' ')
                                                    if [operator == 'IN' 
                                                        or operator == 'NOT IN' 
                                                        or operator == 'in' 
                                                        or operator == 'not in']:
                                                        unit_str+=self.spaces(left_margin+14)+"  - - '"+expression_list[0]+"'\n"
                                                        if len(expression_list) >= 2:
                                                            for x in expression_list[1:]:
                                                                variable = x.strip('][').split(", ")
                                                                for i in range(len(variable)):
                                                                    unit_str+=self.spaces(left_margin+14)+"    - '"+variable[i]+"'\n"
                                                    else:
                                                        unit_str+=self.spaces(left_margin+14)+"  - "+expression_list[0]+"\n"
                                                else:
                                                    question_id, value = expression_list[0], expression_list[1]
                                                    question_id = question_id.strip()
                                                    value = value.strip()
                                                    # Building the context or question based on the node type
                                                    unit_str += self.spaces(left_margin+14)+"  - question: "+question_id+"\n"
                                                    # Adding the value as a string or number based on the content
                                                    if value.isdigit():
                                                        unit_str += self.spaces(left_margin+14)+"  - "+value+"\n"
                                                        unit_str += self.spaces(left_margin+16)+'  type: number\n'
                                                    else:
                                                        unit_str += self.spaces(left_margin+14)+"  - '"+value+"'\n"
                                else:
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1].lower()+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:""\n"
                                    if spl_cond_exp[0] in op.context_variables:
                                        unit_str+=self.spaces(left_margin+12)+"- context: "+spl_cond_exp[0]+"\n"
                                        #print(spl_cond_exp[1])
                                        if [spl_cond_exp[1] == 'IN' 
                                            or spl_cond_exp[1] == 'NOT IN' 
                                            or spl_cond_exp[1] == 'in' 
                                            or spl_cond_exp[1] == 'not in']:
                                            unit_str+=self.spaces(left_margin+12)+"- - '"+spl_cond_exp[2]+"'\n"
                                            if len(spl_cond_exp) >= 4:
                                                for x in spl_cond_exp[3:]:
                                                    variable = x.strip('][').split(", ")
                                                    for i in range(len(variable)):
                                                        unit_str+=self.spaces(left_margin+10)+"  - '"+variable[i]+"'\n"
                                        else:
                                            unit_str+=self.spaces(left_margin+12)+"- '"+spl_cond_exp[2]+"'\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n" 
                                        if spl_cond_exp[2].isdigit():
                                            unit_str+=self.spaces(left_margin+14)+"type: number""\n"
                                            unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                        else:
                                            unit_str+=self.spaces(left_margin+12)+"- '"+spl_cond_exp[2]+"'\n"
                            elif isinstance(value, str) and re.match(r"^[a-zA-Z1-9_]+$", value):
                                # This attribute's value should be nested under 'question'
                                unit_str += self.spaces(left_margin + 6) + attr + ":\n"
                                unit_str += self.spaces(left_margin + 8) + "question: " + value + "\n"
                                #print('read the regex')
                            elif isinstance(value, str):
                                # This attribute's value is a direct string
                                unit_str += self.spaces(left_margin + 6) + attr + ": " + value + "\n"
                                #print('read as string')
                            elif isinstance(value, list):
                                # Handling list values
                                unit_str += self.spaces(left_margin + 6) + attr + ":\n" + self.get_operation_string(value, left_margin=left_margin + 8, in_nav=True)
                            else:
                                logging.error(f'Could not write {str(unit_info)} for {unit}')

                        cond_dict=defn[1] 
                        if cond_dict:
                            unit_str+=self.spaces(left_margin+4)+"conditions:\n"
                            for cond in cond_dict:
                                if isinstance(cond_dict[cond],str):
                                    if 'choice_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                        unit_str+=self.spaces(left_margin+8)+"answer: '"+cond_dict[cond]+"'\n"
                                    elif 'yn_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                        unit_str+=self.spaces(left_margin+8)+"answer: '"+cond_dict[cond]+"'\n"
                                    elif 'num_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: '=='""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: "+cond+"\n"
                                        unit_str+=self.spaces(left_margin+12)+"type: number""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                    elif 'multi_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: 'in'""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: "+cond+"\n"
                                    elif 'msl_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: '=='""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: index\n"
                                        unit_str+=self.spaces(left_margin+12)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+14)+"- question: "+cond+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"- context: index\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                # elif isinstance(cond_dict[cond],str):
                                #     unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                #     unit_str+=self.spaces(left_margin+8)+"attribute: '"+cond_dict[cond]+"'\n"
                                # elif isinstance(cond_dict[cond],str):
                                #     unit_str += self.spaces(left_margin + 6) + '- context: ' + cond + '\n'
                                    #unit_str += self.spaces(left_margin + 6) + '- - \'' + cond_dict[cond] + '\'\n'
                                elif isinstance(cond_dict[cond],list):
                                    unit_str+=self.get_operation_string(cond_dict[cond], left_margin=left_margin+6, in_nav=False)
                                else:
                                    # print(f'Could not write {str(unit_info)}')
                                    logging.error(f'Could not write {str(unit_info)} for {unit}')
                if for_in:
                    previous_for_value = set()  # Initialize before the loop

                    for i in for_in:
                        attr_dict = i[0]
                        for attr in attr_dict:
                            value = attr_dict[attr]
                            if attr == 'for':
                                if value in previous_for_value:
                                    continue  # Skip if we've already processed this attribute value
                                previous_for_value.add(value)  # Mark this value as seen

                                unit_str += "  - name: " + unit + "\n"
                                unit_str += self.spaces(left_margin) + attr + ":\n"
                                unit_str += self.spaces(left_margin + 2) + "question: " + value + "\n"
                                unit_str += self.spaces(left_margin) + "definitions:\n"
                        del attr_dict['for']
                        unit_str += self.spaces(left_margin + 2) + "- attributes:\n"

                        for attr in attr_dict:
                            value = attr_dict[attr]
                            
                            # Special handling for 'quantity' when it's numeric
                            if isinstance(value, int):
                                unit_str += self.spaces(left_margin + 6) + attr + ": " + str(value) + "\n"
                            elif 'true' and 'false' in attr_dict[attr]:
                                unit_str+=self.spaces(left_margin+6)+attr+":"
                                cond_exp_list = attr_dict[attr]
                                spl_cond_exp = cond_exp_list.split(' ')
                                spl_cond_exp = ['NOT IN' if op == 'NOTIN' else op for op in spl_cond_exp]
                                spl_cond_exp.remove('true')
                                spl_cond_exp.remove('false')
                                if sum(op in spl_cond_exp for op in op.arithmetic_ops) >= 2:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[2]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'false':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[-2]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-3]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-1]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[3:-3]
                                elif any(op in spl_cond_exp[4:] for op in op.arithmetic_ops) and sum(op in spl_cond_exp for op in op.arithmetic_ops) == 1:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'false':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[-2]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-3]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[-1]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-3]
                                elif any(op in spl_cond_exp[:3] for op in op.arithmetic_ops) and sum(op in spl_cond_exp for op in op.arithmetic_ops) == 1:
                                    unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    unit_str+=self.spaces(left_margin+8)+"'true':\n"
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1]+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:\n"
                                    unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n"
                                    unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    if 'num_' in spl_cond_exp[2]:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                    spl_cond_exp = spl_cond_exp[3:-1]
                                elif spl_cond_exp[0].startswith("ABS"):
                                    true_cond = op.expression_to_prefix(spl_cond_exp[0])
                                    if len(true_cond) == 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+true_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+true_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+true_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+true_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number"
                                    elif len(true_cond) > 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: '"+true_cond[0]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: "+true_cond[1].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- operation: '"+true_cond[3]+"'\n"
                                        unit_str+=self.spaces(left_margin+18)+"args:\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+true_cond[4]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+true_cond[5]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+true_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number"
                                    if spl_cond_exp[-1].startswith("ABS"):
                                        false_cond = op.expression_to_prefix(spl_cond_exp[-1])
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+false_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+false_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                    else:
                                        #print('printed here', true_cond)
                                        if 'num_' in spl_cond_exp[-1]:
                                            unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                            unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[-1]+"\n"
                                        else:
                                            unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]

                                elif spl_cond_exp[-1].startswith("ABS"):
                                    if 'num_' in spl_cond_exp[0]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[0]+""
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+""
                                    false_cond = op.expression_to_prefix(spl_cond_exp[-1])
                                    if len(true_cond) == 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: "+false_cond[0].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: '"+false_cond[1]+"'\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+16)+"- question: "+false_cond[3]+"\n"
                                        unit_str+=self.spaces(left_margin+18)+"type: number\n"
                                    elif len(true_cond) > 4:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"operation: '"+false_cond[0]+"'\n"
                                        unit_str+=self.spaces(left_margin+10)+"args:\n"
                                        unit_str+=self.spaces(left_margin+12)+"- operation: "+false_cond[1].lower()+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"args:\n"
                                        unit_str+=self.spaces(left_margin+16)+"- operation: '"+false_cond[3]+"'\n"
                                        unit_str+=self.spaces(left_margin+18)+"args:\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+false_cond[4]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+20)+"- question: "+false_cond[5]+"\n"
                                        unit_str+=self.spaces(left_margin+22)+"type: number\n"
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+false_cond[2]+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"type: number\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]
                                else:
                                    if 'num_' in spl_cond_exp[0]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[0]+""
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'true': "+spl_cond_exp[0]+""
                                    if 'num_' in spl_cond_exp[-1]:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false':\n"
                                        unit_str+=self.spaces(left_margin+10)+"question: "+spl_cond_exp[-1]+"\n"
                                    else:
                                        unit_str+="\n"+self.spaces(left_margin+8)+"'false': "+spl_cond_exp[-1]+"\n"
                                    spl_cond_exp = spl_cond_exp[1:-1]
                                #print(spl_cond_exp)
                                #print(len(spl_cond_exp))
                                unit_str+=self.spaces(left_margin+8)+"condition: \n"
                                if 'or' in spl_cond_exp or 'and' in spl_cond_exp:
                                    if 'and' in spl_cond_exp:
                                        outer_op = 'and'
                                    elif 'or' in spl_cond_exp:
                                        outer_op = 'or'
                                    else:
                                        continue
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+outer_op+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:""\n"
                                    spl_cond_exp = ' '.join(spl_cond_exp)
                                    args_list = re.split(r'\b' + outer_op + r'\b', spl_cond_exp)
                                    for expression in args_list:
                                        for operator in op.logical_ops:
                                            if operator in expression:
                                                expression_list = expression.split(operator)
                                                expression_list = [x.strip() for x in expression_list]
                                                unit_str += self.spaces(left_margin+12)+"- operation: '"+operator.lower()+"'\n"
                                                unit_str += self.spaces(left_margin+12)+"  args:\n"
                                                # Extracting the context and value from the condition expression
                                                if expression_list[0] in op.context_variables:
                                                    unit_str+=self.spaces(left_margin+14)+"  - context: "+expression_list[0]+"\n"
                                                    expression_list.remove(expression_list[0])
                                                    expression_list = ' '.join(expression_list)
                                                    #print(expression_list)
                                                    expression_list = expression_list.split(' ')
                                                    if [operator == 'IN' 
                                                        or operator == 'NOT IN' 
                                                        or operator == 'in' 
                                                        or operator == 'not in']:
                                                        unit_str+=self.spaces(left_margin+14)+"  - - '"+expression_list[0]+"'\n"
                                                        if len(expression_list) >= 2:
                                                            for x in expression_list[1:]:
                                                                variable = x.strip('][').split(", ")
                                                                for i in range(len(variable)):
                                                                    unit_str+=self.spaces(left_margin+14)+"    - '"+variable[i]+"'\n"
                                                    else:
                                                        unit_str+=self.spaces(left_margin+14)+"  - "+expression_list[0]+"\n"
                                                else:
                                                    question_id, value = expression_list[0], expression_list[1]
                                                    question_id = question_id.strip()
                                                    value = value.strip()
                                                    # Building the context or question based on the node type
                                                    unit_str += self.spaces(left_margin+14)+"  - question: "+question_id+"\n"
                                                    # Adding the value as a string or number based on the content
                                                    if value.isdigit():
                                                        unit_str += self.spaces(left_margin+14)+"  - "+value+"\n"
                                                        unit_str += self.spaces(left_margin+16)+'  type: number\n'
                                                    else:
                                                        unit_str += self.spaces(left_margin+14)+"  - '"+value+"'\n"
                                else:
                                    unit_str+=self.spaces(left_margin+10)+"operation: '"+spl_cond_exp[1].lower()+"'\n"
                                    unit_str+=self.spaces(left_margin+10)+"args:""\n"
                                    if spl_cond_exp[0] in op.context_variables:
                                        unit_str+=self.spaces(left_margin+12)+"- context: "+spl_cond_exp[0]+"\n"
                                        #print(spl_cond_exp[1])
                                        if [spl_cond_exp[1] == 'IN' 
                                            or spl_cond_exp[1] == 'NOT IN' 
                                            or spl_cond_exp[1] == 'in' 
                                            or spl_cond_exp[1] == 'not in']:
                                            unit_str+=self.spaces(left_margin+12)+"- - '"+spl_cond_exp[2]+"'\n"
                                            if len(spl_cond_exp) >= 4:
                                                for x in spl_cond_exp[3:]:
                                                    variable = x.strip('][').split(", ")
                                                    for i in range(len(variable)):
                                                        unit_str+=self.spaces(left_margin+10)+"  - '"+variable[i]+"'\n"
                                        else:
                                            unit_str+=self.spaces(left_margin+12)+"- '"+spl_cond_exp[2]+"'\n"
                                    else:
                                        unit_str+=self.spaces(left_margin+12)+"- question: "+spl_cond_exp[0]+"\n" 
                                        if spl_cond_exp[2].isdigit():
                                            unit_str+=self.spaces(left_margin+14)+"type: number""\n"
                                            unit_str+=self.spaces(left_margin+12)+"- "+spl_cond_exp[2]+"\n"
                                        else:
                                            unit_str+=self.spaces(left_margin+12)+"- '"+spl_cond_exp[2]+"'\n"
                            elif isinstance(value, str) and re.match(r"^[a-zA-Z1-9_]+$", value):
                                # This attribute's value should be nested under 'question'
                                unit_str += self.spaces(left_margin + 6) + attr + ":\n"
                                unit_str += self.spaces(left_margin + 8) + "question: " + value + "\n"
                            elif isinstance(value, str):
                                # This attribute's value is a direct string
                                unit_str += self.spaces(left_margin + 6) + attr + ": " + value + "\n"
                            elif isinstance(value, list):
                                # Handling list values
                                unit_str += self.spaces(left_margin + 6) + attr + ":\n" + self.get_operation_string(value, left_margin=left_margin + 8, in_nav=True)
                            else:
                                logging.error(f'Could not write {str(unit_info)} for {unit}') 

                        cond_dict = i[1] 
                        if cond_dict:
                            unit_str+=self.spaces(left_margin+4)+"conditions:\n"
                            for cond in cond_dict:
                                if isinstance(cond_dict[cond],str):
                                    if 'choice_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                        unit_str+=self.spaces(left_margin+8)+"answer: '"+cond_dict[cond]+"'\n"
                                    elif 'yn_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                        unit_str+=self.spaces(left_margin+8)+"answer: '"+cond_dict[cond]+"'\n"
                                    elif 'num_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: '=='""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: "+cond+"\n"
                                        unit_str+=self.spaces(left_margin+12)+"type: number""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                    elif 'multi_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: 'in'""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: "+cond+"\n"
                                    elif 'msl_' in cond:
                                        unit_str+=self.spaces(left_margin+6)+"- operation: '=='""\n"
                                        unit_str+=self.spaces(left_margin+8)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+10)+"- question: index\n"
                                        unit_str+=self.spaces(left_margin+12)+"args:""\n"
                                        unit_str+=self.spaces(left_margin+14)+"- question: "+cond+"\n"
                                        unit_str+=self.spaces(left_margin+14)+"- context: index\n"
                                        unit_str+=self.spaces(left_margin+10)+"- "+cond_dict[cond]+"\n"
                                # elif isinstance(cond_dict[cond],str):
                                #     unit_str+=self.spaces(left_margin+6)+'- question: '+cond+"\n"
                                #     unit_str+=self.spaces(left_margin+8)+"attribute: '"+cond_dict[cond]+"'\n"
                                # elif isinstance(cond_dict[cond],str):
                                #     unit_str += self.spaces(left_margin + 6) + '- context: ' + cond + '\n'
                                    #unit_str += self.spaces(left_margin + 6) + '- - \'' + cond_dict[cond] + '\'\n'
                                elif isinstance(cond_dict[cond],list):
                                    unit_str+=self.get_operation_string(cond_dict[cond], left_margin=left_margin+6, in_nav=False)
                                else:
                                    # print(f'Could not write {str(unit_info)}')
                                    logging.error(f'Could not write {str(unit_info)} for {unit}')
            else:
                # print(f'Unit {unit} has no definitions')
                logging.error(f'Unit {unit} has no definitions')
            
        except:
            # print(f"ERR: was not able to stringify \n{unit_str}")
            logging.error(f"ERR: was not able to stringify \n{unit_str}")
        unit_str+='\n'
        return unit_str

    def write_interp(self, treename, interpversion):
        tree_name = treename
        interp_version = interpversion

        interp_yaml_str = "application: rtn\nname: "+tree_name+"\nschemaVersion: '1.0.0'\nversion: "+interp_version+"\n\noutcomes:\n\n"
        
        for unit_code in self.cwis:
            interp_yaml_str+=self.stringify_cwi(unit_code)
            

                #     try:
                #         if 'CWI' not in str(self.cwis[unit_code][i]) and ':' in str(self.cwis[unit_code][i]):
                #             attribute = str(self.cwis[unit_code][i]).split(': ')
                #             if '_' in attribute[1]:
                #                 if ('*' in str(attribute[1]) or
                #                     '/' in str(attribute[1]) or
                #                     '+' in str(attribute[1]) or
                #                     '-' in str(attribute[1]) or
                #                     'abs' in str(attribute[1])):
                #                     attribute_value = attribute[1]
                #                     count = 0
                #                     for a in attribute_value:
                #                         if a.isspace() == True:
                #                             count+=1
                #                         else:
                #                             continue
                #                     if count > 0:
                #                         attribute_values = attribute_value.split(' ')
                #                     else:
                #                         attribute_values = re.split('(\W)', attribute_value)
                #                     interp_yaml_str+="\n      "+attribute[0]+":\n        operation: '"+attribute_values[1]+"'\n        args:"
                #                     if '_' in attribute_values[0]:
                #                         interp_yaml_str+="\n          - question: "+attribute_values[0]
                #                     else:
                #                         interp_yaml_str+="\n          - "+attribute_values[0]
                #                     if '_' in attribute_values[2]:
                #                         interp_yaml_str+="\n          - question: "+attribute_values[2]
                #                     else:
                #                         interp_yaml_str+="\n          - "+attribute_values[2]
                #                 else:
                #                     interp_yaml_str += "\n      "+attribute[0]+":\n        question: "+attribute[1]
                #             else:
                #                 interp_yaml_str += "\n      "+attribute[0]+": "+attribute[1]
                #         else:
                #             continue
                #     except:
                #         logging.error('COULD NOT WRITE ATTRIBUTE " '+str(attribute)+'" FOR "'+cwi+'" TO INTERPRETATION FILE')
                # interp_yaml_str += "\n    conditions:\n      "
                # for j in range(len(self.cwis[unit_code])):
                #     try:
                #         if ':' not in str(self.cwis[unit_code][j]) and ('==' in str(self.cwis[unit_code][j]) or
                #                                                     '!=' in str(self.cwis[unit_code][j]) or
                #                                                     '>' in str(self.cwis[unit_code][j]) or
                #                                                     '<' in str(self.cwis[unit_code][j]) or
                #                                                     '>=' in str(self.cwis[unit_code][j]) or
                #                                                     '<=' in str(self.cwis[unit_code][j]) or
                #                                                     'exists' in str(self.cwis[unit_code][j])):
                #             condition = str(self.cwis[unit_code][j])
                #             count = 0
                #             for a in condition:
                #                 if a.isspace() == True:
                #                     count += 1
                #                 else:
                #                     continue
                #             if count > 0:
                #                 condition = condition.split(' ')
                #             else:
                #                 condition = re.split('(\W)', condition)
                #             if 'choice' in condition[0]:
                #                 interp_yaml_str += "- question: "+condition[0]+"\n        answer: '"+condition[2]+"'\n      "
                #             else:
                #                 interp_yaml_str += "- operation: '"+condition[1]+"'\n        args:"
                #                 if '_' in condition[0]:
                #                     interp_yaml_str+="\n          - question: "+condition[0]
                #                 else:
                #                     interp_yaml_str+="\n          - "+condition[0]
                #                 if '_' in condition[2]:
                #                     interp_yaml_str+="\n          - question: "+condition[2]
                #                 else:
                #                     interp_yaml_str+="\n          - "+condition[2]
                #         else:
                #             continue
        #             except:
        #                 logging.error('COULD NOT WRITE CONDITION " '+str(condition)+'" FOR "'+cwi+'" TO INTERPRETATION FILE')
        #         interp_yaml_str += "\n\n  "
        #     except:
        #         logging.error('COULD NOT WRITE CWI " '+unit_code+'" TO INTERPRETATION FILE')
        self.interp_file.write(interp_yaml_str)
        return interp_yaml_str

    def create_files(self, treename):
    
        dirname=".\\GENERATED_"+treename+"_Navigation_"+dt.datetime.now().strftime("%d-%b-%Y-%H%M%S.%f")
        log_dir=dirname+"\\Log_Files"
        nav_file_name=dirname+"\\"+treename+'_nav.yaml'
        interp_file_name = dirname+"\\"+treename+"_interp.yaml"
        os.mkdir(dirname)
        os.mkdir(log_dir)

        logfile=log_dir+'\\'+treename+'.log'
        logging.basicConfig(
            level=logging.DEBUG,
            format='{asctime} {levelname:<8} {message}',
            style='{',
            filename=logfile,
            filemode='a',
        )

        return nav_file_name, interp_file_name