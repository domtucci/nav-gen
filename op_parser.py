from ast import operator
from cmath import exp
import math
import re
from turtle import pos
from xml.etree.ElementPath import ops
from data_structures import Stack
import time

arithmetic_ops=['+','-','/','*','^','NEG','ABS','CEIL','FLOOR','ROUND','MAX','MIN']
logical_ops=['==','!=','>','<','>=','<=','IN','NOT IN','NOT','OR','AND', 'includes']
ops=arithmetic_ops+logical_ops+['(',')']
context_variables = ['device_location', 'company_code', 'state_id', 'contract_code', 'activity_ids', 'worker_number', 'area', 'project_code', 'subsidiary_code', 'ticket_id']
filter_ops = ['starts_with', 'ends_with', 'contains', 'exists', 'and', 'or', 'not', 'equals']
self_ops = ['unit_code', 'activity_code','description','short_description', 'contract_code', 'project_code']

def get_priority(op):
    op_prio={
        '+':1,
        '-':1,
        '/':2,
        '*':2,
        '^':3,
        'NEG':3,
        'ABS':3,
        'CEIL':3,
        'FLOOR':3,
        'ROUND':3,
        'MAX':3,
        'MIN':3,
        '==':3,
        '!=':3,
        '>':3,
        '<':3,
        '>=':3,
        '<=':3,
        'IN':3, 
        'NOT IN':3,
        'NOT':3,
        'OR':3,
        'AND':3
    }
    try:
        return op_prio[op]
    except KeyError:
        print(f"{op} is not a valid operator")

def is_operation(expr):
    for ch in expr:
        if ch in arithmetic_ops and '_' in expr:
            return True
    return False

def is_comparison(expr):
    for ch in expr:
        if ch in logical_ops:
            return True
    return False

def is_operator(op):
    return (is_arithmetic_operator(op) or is_logical_operator(op))

def is_operand(op):
    return not(is_arithmetic_operator(op) or is_logical_operator(op) or op in ['(',')'])


def is_arithmetic_operator(op):
    operators=['+','-','/','*','^','NEG','ABS','CEIL','FLOOR','ROUND','MAX','MIN']
    if op in operators:
        return True
    return False

def is_logical_operator(op):
    operators=['==','!=','>','<','>=','<=','IN','NOT IN','NOT','OR','AND']
    if op in operators:
        return True
    return False

def reverse_expression(exp):
    rev= exp[::-1]
    rev=rev.replace('(','~')
    rev=rev.replace(')','(')
    rev=rev.replace('~',')')
    return rev

def add_delim(delim_list, expr, ch):
    if isinstance(expr, str):
        for c in delim_list:
            expr=expr.replace(c,ch+c+ch)
        expr=expr.replace(ch+ch,ch)
        if expr[0]==ch:
            expr=expr[1:]
        if expr[-1]==ch:
            expr=expr[:-1]
    # elif isinstance(expr, list):
    #     for delim in delim_list:
    #         for i,ch in enumerate(expr):

    return expr
    
def expression_to_postfix(infix):
    delim='|'
    infix=add_delim(ops,infix,delim)
    if isinstance(infix,str):
        infix=infix.split(delim)

    infix=['(']+infix+[')']
    #print(infix)
    char_stack=Stack(infix[0])
    postfix=[]
    for term in infix[1:]:
        if is_operand(term):
            postfix.append(term)
        elif term=='(':
            char_stack.push(term)
        elif term==')':
            while not(char_stack.isEmpty()) and char_stack.peek() !='(':
                postfix.append(char_stack.pop())
            if not(char_stack.isEmpty()) and char_stack.peek()!='(':
                print('Term not recognized')
            else:
                char_stack.pop()
        elif is_operator(term):
            while (not char_stack.isEmpty() and char_stack.peek()not in ['(',')'] and get_priority(term)<=get_priority(char_stack.peek())):
                if term=='^' and char_stack.container.get_tail()==term:
                    break
                postfix.append(char_stack.pop())
            char_stack.push(term)

    while not char_stack.isEmpty():
        postfix.append(char_stack.pop())
    
    last=[0,'']
    for i,ch in enumerate(postfix):
        if is_operator(ch) and ch==last[1]:
            postfix.pop(last[0])
            last=[i,ch]
        elif is_operator(ch) and ch!=last[1]:
            last=[i,ch]
        if i < len(postfix):
            postfix[i]=postfix[i].strip()


    #print(postfix)
    return postfix



def expression_to_prefix(infix):
    post=expression_to_postfix(infix)
    char_stack=Stack()
    
    for term in post:
        if is_operator(term):
            operand1=char_stack.pop()
            operand2=char_stack.pop()
            if term in ['-','/']:
                char_stack.push(operand1)
                char_stack.push(operand2)
            else:
                char_stack.push(operand2)
                char_stack.push(operand1)
            char_stack.push(term)
            
        else:
            char_stack.push(term)
    ans=[]
    while not char_stack.isEmpty():
        ch=char_stack.pop()
        if ch.strip():
            ans.append(ch)
    #print(ans)
    
    return ans



#expression_to_prefix("CEIL(ABS((new_cable_ft+new_cable_ft2)*(num_place_coax/2)))")