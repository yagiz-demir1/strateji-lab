"""Kural kurucudan Python strateji kodu üreten modül (G-126)."""

import json
from typing import Any, Dict, List, Union
from stratlab.indicators import registry as indicator_registry

def rules_to_code(name: str, entry: List[dict], exit: List[dict], 
                  entry_join: str = "ve", exit_join: str = "veya", 
                  direction: str = "uzun") -> str:
    """Kural listelerini çalıştırılabilir Python strateji koduna çevirir."""
    # Girdi doğrulamaları
    if not name or not name.strip():
        raise ValueError("strateji adı (name) boş olamaz")
    if not entry:
        raise ValueError("giriş kuralı listesi en az bir kural içermelidir")
    if not exit:
        raise ValueError("çıkış kuralı listesi en az bir kural içermelidir")
    if entry_join not in ("ve", "veya"):
        raise ValueError(f"geçersiz giriş bağlacı (entry_join): {entry_join} (ve/veya olmalı)")
    if exit_join not in ("ve", "veya"):
        raise ValueError(f"geçersiz çıkış bağlacı (exit_join): {exit_join} (ve/veya olmalı)")
    if direction not in ("uzun", "kisa"):
        raise ValueError(f"geçersiz yön (direction): {direction} (uzun/kisa olmalı)")

    allowed_ops = (">", "<", "crosses_above", "crosses_below")
    
    # Parametre ve gösterge haritalama
    strat_params = {}
    unique_indicator_defs = {} # (name, tuple(sorted_params.items())) -> mapping_of_param_names
    param_base_counts = {}
    
    threshold_counter = 1
    rule_thresholds = {}  # id(rule_dict) -> param_name

    def scan_specs(rules):
        nonlocal threshold_counter
        for r in rules:
            if r["op"] not in allowed_ops:
                raise ValueError(f"bilinmeyen işlem: {r['op']}")
            
            for part in ["left", "right"]:
                spec = r.get(part)
                if not isinstance(spec, dict):
                    continue
                
                ind_name = spec["name"]
                if ind_name == "close":
                    continue
                
                try:
                    defn = indicator_registry.get(ind_name)
                except ValueError:
                    raise ValueError(f"bilinmeyen gösterge: {ind_name}")
                
                col = spec.get("column")
                if col and col not in defn.outputs:
                    raise ValueError(f"göstergede ({ind_name}) olmayan çıktı sütunu: {col}")
                
                p_dict = spec.get("params") or {}
                if p_dict:
                    p_items = tuple(sorted(p_dict.items()))
                    key = (ind_name, p_items)
                    if key not in unique_indicator_defs:
                        mapping = {}
                        for pk, pv in p_items:
                            base = f"{ind_name}_{pk}"
                            count = param_base_counts.get(base, 0)
                            p_name = base if count == 0 else f"{base}_{count + 1}"
                            param_base_counts[base] = count + 1
                            mapping[pk] = p_name
                            strat_params[p_name] = pv
                        unique_indicator_defs[key] = mapping
            
            if not isinstance(r["right"], dict):
                p_name = f"esik_{threshold_counter}"
                threshold_counter += 1
                strat_params[p_name] = float(r["right"])
                rule_thresholds[id(r)] = p_name

    scan_specs(entry)
    scan_specs(exit)

    var_lines = []
    unique_vars = {} # (name, params_tuple, col) -> variable_name
    v_counter = 1

    def get_var(spec):
        nonlocal v_counter
        ind_name = spec["name"]
        p_dict = spec.get("params") or {}
        p_items = tuple(sorted(p_dict.items()))
        col = spec.get("column")
        key = (ind_name, p_items, col)
        
        if key in unique_vars:
            return unique_vars[key]
        
        v_name = f"v{v_counter}"
        v_counter += 1
        unique_vars[key] = v_name
        
        if ind_name == "close":
            var_lines.append(f"    {v_name} = f.close")
        else:
            p_map = unique_indicator_defs.get((ind_name, p_items), {})
            args = ", ".join(f"{k}=p.{v}" for k, v in p_map.items())
            defn = indicator_registry.get(ind_name)
            
            call = f"g.{ind_name}({args})"
            if col:
                if len(defn.outputs) > 1:
                    var_lines.append(f"    {v_name} = {call}[{json.dumps(col)}]")
                else:
                    var_lines.append(f"    {v_name} = {call}")
            elif len(defn.outputs) > 1:
                var_lines.append(f"    {v_name} = {call}.iloc[:, 0]")
            else:
                var_lines.append(f"    {v_name} = {call}")
        return v_name

    cond_counter = 1
    def build_expr(rules, join_type):
        nonlocal cond_counter
        cond_vars = []
        for r in rules:
            l_var = get_var(r["left"])
            if isinstance(r["right"], dict):
                r_expr = get_var(r["right"])
                r_is_scalar = False
            else:
                r_expr = f"p.{rule_thresholds[id(r)]}"
                r_is_scalar = True
            
            c_name = f"c{cond_counter}"
            cond_counter += 1
            op = r["op"]
            
            if op == ">":
                line = f"({l_var} > {r_expr})"
            elif op == "<":
                line = f"({l_var} < {r_expr})"
            elif op == "crosses_above":
                if r_is_scalar:
                    line = f"(({l_var}.shift(1) <= {r_expr}) & ({l_var} > {r_expr}))"
                else:
                    line = f"(({l_var}.shift(1) <= {r_expr}.shift(1)) & ({l_var} > {r_expr}))"
            elif op == "crosses_below":
                if r_is_scalar:
                    line = f"(({l_var}.shift(1) >= {r_expr}) & ({l_var} < {r_expr}))"
                else:
                    line = f"(({l_var}.shift(1) >= {r_expr}.shift(1)) & ({l_var} < {r_expr}))"
            
            var_lines.append(f"    {c_name} = {line}.fillna(False).astype(bool)")
            cond_vars.append(c_name)
            
        op_sym = " & " if join_type == "ve" else " | "
        return f"({op_sym.join(cond_vars)})"

    entry_expr = build_expr(entry, entry_join)
    exit_expr = build_expr(exit, exit_join)

    header = f"@strateji(ad={json.dumps(name)}, parametreler={json.dumps(strat_params)}, yon={json.dumps(direction)})"
    lines = [
        header,
        "def strategy(f, g, p):",
    ] + var_lines + [
        f"    return {entry_expr}, {exit_expr}"
    ]
    
    return "\n".join(lines) + "\n"
