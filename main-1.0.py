from __future__ import annotations

import ast
import json
import math
import os
import sys
import threading
import tkinter as tk
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

import customtkinter as ctk


class SafeEvalError(Exception):
    pass


class SafeEvaluator:
    _bin_ops: dict[type[ast.operator], Callable[[float, float], float]] = {
        ast.Add: lambda a, b: a + b,
        ast.Sub: lambda a, b: a - b,
        ast.Mult: lambda a, b: a * b,
        ast.Div: lambda a, b: a / b,
        ast.Mod: lambda a, b: a % b,
        ast.Pow: lambda a, b: a**b,
    }
    _un_ops: dict[type[ast.unaryop], Callable[[float], float]] = {
        ast.UAdd: lambda a: +a,
        ast.USub: lambda a: -a,
    }

    def __init__(self, names: dict[str, float] | None = None, funcs: dict[str, Callable[..., float]] | None = None):
        self._names = names or {}
        self._funcs = funcs or {}

    def eval(self, expr: str) -> float:
        try:
            node = ast.parse(expr, mode="eval")
        except SyntaxError as e:
            raise SafeEvalError("syntax") from e
        return float(self._eval_node(node.body))

    def _eval_node(self, node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)

        if isinstance(node, ast.BinOp):
            op = self._bin_ops.get(type(node.op))
            if op is None:
                raise SafeEvalError("binop")
            return op(self._eval_node(node.left), self._eval_node(node.right))

        if isinstance(node, ast.UnaryOp):
            op = self._un_ops.get(type(node.op))
            if op is None:
                raise SafeEvalError("unop")
            return op(self._eval_node(node.operand))

        if isinstance(node, ast.Name):
            if node.id in self._names:
                return float(self._names[node.id])
            raise SafeEvalError("name")

        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn = self._funcs.get(node.func.id)
            if fn is None:
                raise SafeEvalError("func")
            if node.keywords:
                raise SafeEvalError("kw")
            args = [self._eval_node(a) for a in node.args]
            return float(fn(*args))

        raise SafeEvalError("node")


def fmt_number(x: float) -> str:
    if math.isfinite(x) and abs(x) < 1e-12:
        x = 0.0
    if isinstance(x, float):
        return f"{x:.12g}"
    return str(x)


def _app_state_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    p = Path(base) / "ProjektKalkulatora"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _asset_path(name: str) -> Path:
    return Path(__file__).resolve().parent / name


class HistoryStore:
    def __init__(self, name: str) -> None:
        self._path = _app_state_dir() / f"history_{name}.json"

    def load(self) -> list[str]:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(data, list) and all(isinstance(x, str) for x in data):
                return data
        except Exception:
            pass
        return []

    def save(self, items: list[str]) -> None:
        try:
            self._path.write_text(json.dumps(items[-50:], ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass


class ConfigStore:
    def __init__(self) -> None:
        self._path = _app_state_dir() / "config.json"

    def _load(self) -> dict[str, Any]:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save(self, data: dict[str, Any]) -> None:
        try:
            self._path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def load_lang(self) -> str:
        data = self._load()
        lang = data.get("lang")
        if lang in {
            "pl",
            "en",
            "de",
            "fr",
            "es",
            "it",
            "pt",
            "nl",
            "cs",
            "sk",
            "uk",
            "ru",
        }:
            return str(lang)
        return "pl"

    def save_lang(self, lang: str) -> None:
        data = self._load()
        data["lang"] = lang
        self._save(data)

    def load_appearance(self) -> str:
        data = self._load()
        mode = data.get("appearance")
        if mode in {"system", "light", "dark"}:
            return str(mode)
        return "system"

    def save_appearance(self, mode: str) -> None:
        data = self._load()
        data["appearance"] = mode
        self._save(data)


TRANSLATIONS: dict[str, dict[str, str]] = {
    "pl": {
        "app_title": "Kalkulator",
        "tab_std": "Std",
        "tab_sci": "Nauk.",
        "tab_graph": "Wykres",
        "tab_prog": "Prog.",
        "tab_dates": "Daty",
        "tab_curr": "Waluty",
        "hdr_std": "Standardowy",
        "hdr_sci": "Naukowy",
        "hdr_graph": "Tworzenie wykresÃ³w",
        "hdr_prog": "Programisty",
        "hdr_dates": "Obliczanie dat",
        "hdr_curr": "Waluty",
        "btn_history": "Historia",
        "btn_clear_history": "WyczyÅÄ historiÄ",
        "err": "BÅÄd",
        "currency_amount": "Kwota",
        "currency_convert": "Przelicz",
        "currency_fetching": "Pobieranie kursÃ³wâ¦",
        "currency_no_internet": "Nie masz internetu, sprÃ³buj ponownie pÃ³Åºniej",
        "currency_rates": "Kursy ECB: {date}",
        "settings_language": "JÄzyk",
        "settings_title": "Ustawienia",
        "settings_creator": "TwÃ³rca:",
        "settings_version": "Wersja:",
        "settings_theme": "Motyw",
        "settings_theme_system": "Automatyczny (system)",
        "settings_theme_light": "Jasny",
        "settings_theme_dark": "Ciemny",
        "settings_theme_system_state": "System: {mode}",
        "settings_lang_pl": "Polski",
        "settings_lang_en": "English",
        "settings_lang_de": "Deutsch",
        "settings_lang_fr": "FranÃ§ais",
        "settings_lang_es": "EspaÃ±ol",
        "settings_lang_it": "Italiano",
        "settings_lang_pt": "PortuguÃªs",
        "settings_lang_nl": "Nederlands",
        "settings_lang_cs": "ÄeÅ¡tina",
        "settings_lang_sk": "SlovenÄina",
        "settings_lang_uk": "Ð£ÐºÑÐ°ÑÐ½ÑÑÐºÐ°",
        "settings_lang_ru": "Ð ÑÑÑÐºÐ¸Ð¹",
        "settings_note": "Ustawienia zapisywane sÄ automatycznie.",
    },
    "en": {
        "app_title": "Calculator",
        "tab_std": "Std",
        "tab_sci": "Sci.",
        "tab_graph": "Graph",
        "tab_prog": "Dev",
        "tab_dates": "Dates",
        "tab_curr": "FX",
        "hdr_std": "Standard",
        "hdr_sci": "Scientific",
        "hdr_graph": "Graphing",
        "hdr_prog": "Programmer",
        "hdr_dates": "Dates",
        "hdr_curr": "Currency",
        "btn_history": "History",
        "btn_clear_history": "Clear history",
        "err": "Error",
        "currency_amount": "Amount",
        "currency_convert": "Convert",
        "currency_fetching": "Fetching ratesâ¦",
        "currency_no_internet": "No internet connection, try again later",
        "currency_rates": "ECB rates: {date}",
        "settings_language": "Language",
        "settings_title": "Settings",
        "settings_creator": "Creator:",
        "settings_version": "Version:",
        "settings_theme": "Theme",
        "settings_theme_system": "Automatic (system)",
        "settings_theme_light": "Light",
        "settings_theme_dark": "Dark",
        "settings_theme_system_state": "System: {mode}",
        "settings_lang_pl": "Polski",
        "settings_lang_en": "English",
        "settings_lang_de": "Deutsch",
        "settings_lang_fr": "FranÃ§ais",
        "settings_lang_es": "EspaÃ±ol",
        "settings_lang_it": "Italiano",
        "settings_lang_pt": "PortuguÃªs",
        "settings_lang_nl": "Nederlands",
        "settings_lang_cs": "ÄeÅ¡tina",
        "settings_lang_sk": "SlovenÄina",
        "settings_lang_uk": "Ð£ÐºÑÐ°ÑÐ½ÑÑÐºÐ°",
        "settings_lang_ru": "Ð ÑÑÑÐºÐ¸Ð¹",
        "settings_note": "Settings are saved automatically.",
    },
    "de": {
        "app_title": "Rechner",
        "tab_std": "Std",
        "tab_sci": "Wiss.",
        "tab_graph": "Graph",
        "tab_prog": "Dev",
        "tab_dates": "Datum",
        "tab_curr": "FX",
        "hdr_std": "Standard",
        "hdr_sci": "Wissenschaftlich",
        "hdr_graph": "Graphen",
        "hdr_prog": "Programmierer",
        "hdr_dates": "Datum",
        "hdr_curr": "WÃ¤hrung",
        "btn_history": "Verlauf",
        "btn_clear_history": "Verlauf lÃ¶schen",
        "err": "Fehler",
        "currency_amount": "Betrag",
        "currency_convert": "Umrechnen",
        "currency_fetching": "Kurse werden geladenâ¦",
        "currency_no_internet": "Keine Internetverbindung, spÃ¤ter erneut versuchen",
        "currency_rates": "EZB-Kurse: {date}",
        "settings_language": "Sprache",
        "settings_title": "Einstellungen",
        "settings_creator": "Ersteller:",
        "settings_version": "Version:",
        "settings_theme": "Design",
        "settings_theme_system": "Automatisch (System)",
        "settings_theme_light": "Hell",
        "settings_theme_dark": "Dunkel",
        "settings_theme_system_state": "System: {mode}",
        "settings_note": "Einstellungen werden automatisch gespeichert.",
    },
    "fr": {
        "app_title": "Calculatrice",
        "tab_std": "Std",
        "tab_sci": "Sci.",
        "tab_graph": "Graph",
        "tab_prog": "Dev",
        "tab_dates": "Dates",
        "tab_curr": "FX",
        "hdr_std": "Standard",
        "hdr_sci": "Scientifique",
        "hdr_graph": "Graphiques",
        "hdr_prog": "Programmeur",
        "hdr_dates": "Dates",
        "hdr_curr": "Devise",
        "btn_history": "Historique",
        "btn_clear_history": "Effacer l'historique",
        "err": "Erreur",
        "currency_amount": "Montant",
        "currency_convert": "Convertir",
        "currency_fetching": "RÃ©cupÃ©ration des tauxâ¦",
        "currency_no_internet": "Pas de connexion Internet, rÃ©essayez plus tard",
        "currency_rates": "Taux BCE : {date}",
        "settings_language": "Langue",
        "settings_title": "ParamÃ¨tres",
        "settings_creator": "CrÃ©ateur :",
        "settings_version": "Version :",
        "settings_theme": "ThÃ¨me",
        "settings_theme_system": "Automatique (systÃ¨me)",
        "settings_theme_light": "Clair",
        "settings_theme_dark": "Sombre",
        "settings_theme_system_state": "SystÃ¨me : {mode}",
        "settings_note": "Les paramÃ¨tres sont enregistrÃ©s automatiquement.",
    },
    "es": {
        "app_title": "Calculadora",
        "tab_std": "Std",
        "tab_sci": "Cien.",
        "tab_graph": "Graf",
        "tab_prog": "Dev",
        "tab_dates": "Fechas",
        "tab_curr": "FX",
        "hdr_std": "EstÃ¡ndar",
        "hdr_sci": "CientÃ­fica",
        "hdr_graph": "GrÃ¡ficas",
        "hdr_prog": "Programador",
        "hdr_dates": "Fechas",
        "hdr_curr": "Moneda",
        "btn_history": "Historial",
        "btn_clear_history": "Borrar historial",
        "err": "Error",
        "currency_amount": "Importe",
        "currency_convert": "Convertir",
        "currency_fetching": "Obteniendo tasasâ¦",
        "currency_no_internet": "Sin Internet, intÃ©ntalo de nuevo mÃ¡s tarde",
        "currency_rates": "Tasas BCE: {date}",
        "settings_language": "Idioma",
        "settings_title": "Ajustes",
        "settings_creator": "Creador:",
        "settings_version": "VersiÃ³n:",
        "settings_theme": "Tema",
        "settings_theme_system": "AutomÃ¡tico (sistema)",
        "settings_theme_light": "Claro",
        "settings_theme_dark": "Oscuro",
        "settings_theme_system_state": "Sistema: {mode}",
        "settings_note": "La configuraciÃ³n se guarda automÃ¡ticamente.",
    },
    "it": {
        "app_title": "Calcolatrice",
        "tab_std": "Std",
        "tab_sci": "Sci.",
        "tab_graph": "Graf",
        "tab_prog": "Dev",
        "tab_dates": "Date",
        "tab_curr": "FX",
        "hdr_std": "Standard",
        "hdr_sci": "Scientifica",
        "hdr_graph": "Grafici",
        "hdr_prog": "Programmatore",
        "hdr_dates": "Date",
        "hdr_curr": "Valuta",
        "btn_history": "Cronologia",
        "btn_clear_history": "Cancella cronologia",
        "err": "Errore",
        "currency_amount": "Importo",
        "currency_convert": "Converti",
        "currency_fetching": "Recupero tassiâ¦",
        "currency_no_internet": "Nessuna connessione Internet, riprova piÃ¹ tardi",
        "currency_rates": "Tassi BCE: {date}",
        "settings_language": "Lingua",
        "settings_title": "Impostazioni",
        "settings_creator": "Creatore:",
        "settings_version": "Versione:",
        "settings_theme": "Tema",
        "settings_theme_system": "Automatico (sistema)",
        "settings_theme_light": "Chiaro",
        "settings_theme_dark": "Scuro",
        "settings_theme_system_state": "Sistema: {mode}",
        "settings_note": "Le impostazioni vengono salvate automaticamente.",
    },
    "pt": {
        "app_title": "Calculadora",
        "tab_std": "Std",
        "tab_sci": "Cien.",
        "tab_graph": "Graf",
        "tab_prog": "Dev",
        "tab_dates": "Datas",
        "tab_curr": "FX",
        "hdr_std": "PadrÃ£o",
        "hdr_sci": "CientÃ­fica",
        "hdr_graph": "GrÃ¡ficos",
        "hdr_prog": "Programador",
        "hdr_dates": "Datas",
        "hdr_curr": "Moeda",
        "btn_history": "HistÃ³rico",
        "btn_clear_history": "Limpar histÃ³rico",
        "err": "Erro",
        "currency_amount": "Valor",
        "currency_convert": "Converter",
        "currency_fetching": "A obter taxasâ¦",
        "currency_no_internet": "Sem Internet, tente novamente mais tarde",
        "currency_rates": "Taxas BCE: {date}",
        "settings_language": "Idioma",
        "settings_title": "DefiniÃ§Ãµes",
        "settings_creator": "Criador:",
        "settings_version": "VersÃ£o:",
        "settings_theme": "Tema",
        "settings_theme_system": "AutomÃ¡tico (sistema)",
        "settings_theme_light": "Claro",
        "settings_theme_dark": "Escuro",
        "settings_theme_system_state": "Sistema: {mode}",
        "settings_note": "As definiÃ§Ãµes sÃ£o guardadas automaticamente.",
    },
    "nl": {
        "app_title": "Rekenmachine",
        "tab_std": "Std",
        "tab_sci": "Sci.",
        "tab_graph": "Graf",
        "tab_prog": "Dev",
        "tab_dates": "Data",
        "tab_curr": "FX",
        "hdr_std": "Standaard",
        "hdr_sci": "Wetenschappelijk",
        "hdr_graph": "Grafieken",
        "hdr_prog": "Programmeur",
        "hdr_dates": "Datums",
        "hdr_curr": "Valuta",
        "btn_history": "Geschiedenis",
        "btn_clear_history": "Geschiedenis wissen",
        "err": "Fout",
        "currency_amount": "Bedrag",
        "currency_convert": "Converteren",
        "currency_fetching": "Koersen ophalenâ¦",
        "currency_no_internet": "Geen internet, probeer het later opnieuw",
        "currency_rates": "ECB-koersen: {date}",
        "settings_language": "Taal",
        "settings_title": "Instellingen",
        "settings_creator": "Maker:",
        "settings_version": "Versie:",
        "settings_theme": "Thema",
        "settings_theme_system": "Automatisch (systeem)",
        "settings_theme_light": "Licht",
        "settings_theme_dark": "Donker",
        "settings_theme_system_state": "Systeem: {mode}",
        "settings_note": "Instellingen worden automatisch opgeslagen.",
    },
    "cs": {
        "app_title": "KalkulaÄka",
        "tab_std": "Std",
        "tab_sci": "VÄd.",
        "tab_graph": "Graf",
        "tab_prog": "Dev",
        "tab_dates": "Data",
        "tab_curr": "FX",
        "hdr_std": "StandardnÃ­",
        "hdr_sci": "VÄdeckÃ¡",
        "hdr_graph": "Grafy",
        "hdr_prog": "ProgramÃ¡tor",
        "hdr_dates": "Data",
        "hdr_curr": "MÄna",
        "btn_history": "Historie",
        "btn_clear_history": "Smazat historii",
        "err": "Chyba",
        "currency_amount": "ÄÃ¡stka",
        "currency_convert": "PÅevÃ©st",
        "currency_fetching": "NaÄÃ­tÃ¡m kurzyâ¦",
        "currency_no_internet": "NenÃ­ internet, zkuste to pozdÄji",
        "currency_rates": "Kurzy ECB: {date}",
        "settings_language": "Jazyk",
        "settings_title": "NastavenÃ­",
        "settings_creator": "TvÅ¯rce:",
        "settings_version": "Verze:",
        "settings_theme": "Motiv",
        "settings_theme_system": "Automaticky (systÃ©m)",
        "settings_theme_light": "SvÄtlÃ½",
        "settings_theme_dark": "TmavÃ½",
        "settings_theme_system_state": "SystÃ©m: {mode}",
        "settings_note": "NastavenÃ­ se uklÃ¡dajÃ­ automaticky.",
    },
    "sk": {
        "app_title": "KalkulaÄka",
        "tab_std": "Std",
        "tab_sci": "Veda",
        "tab_graph": "Graf",
        "tab_prog": "Dev",
        "tab_dates": "DÃ¡ta",
        "tab_curr": "FX",
        "hdr_std": "Å tandard",
        "hdr_sci": "VedeckÃ¡",
        "hdr_graph": "Grafy",
        "hdr_prog": "ProgramÃ¡tor",
        "hdr_dates": "DÃ¡ta",
        "hdr_curr": "Mena",
        "btn_history": "HistÃ³ria",
        "btn_clear_history": "VymazaÅ¥ histÃ³riu",
        "err": "Chyba",
        "currency_amount": "Suma",
        "currency_convert": "PrepoÄÃ­taÅ¥",
        "currency_fetching": "SÅ¥ahujem kurzyâ¦",
        "currency_no_internet": "Bez internetu, skÃºste neskÃ´r",
        "currency_rates": "Kurzy ECB: {date}",
        "settings_language": "Jazyk",
        "settings_title": "Nastavenia",
        "settings_creator": "Tvorca:",
        "settings_version": "Verzia:",
        "settings_theme": "MotÃ­v",
        "settings_theme_system": "Automaticky (systÃ©m)",
        "settings_theme_light": "SvetlÃ½",
        "settings_theme_dark": "TmavÃ½",
        "settings_theme_system_state": "SystÃ©m: {mode}",
        "settings_note": "Nastavenia sa ukladajÃº automaticky.",
    },
    "uk": {
        "app_title": "ÐÐ°Ð»ÑÐºÑÐ»ÑÑÐ¾Ñ",
        "tab_std": "Ð¡ÑÐ´",
        "tab_sci": "ÐÐ°ÑÐº.",
        "tab_graph": "ÐÑÐ°Ñ",
        "tab_prog": "Dev",
        "tab_dates": "ÐÐ°ÑÐ¸",
        "tab_curr": "ÐÐ°Ð».",
        "hdr_std": "Ð¡ÑÐ°Ð½Ð´Ð°ÑÑÐ½Ð¸Ð¹",
        "hdr_sci": "ÐÐ°ÑÐºÐ¾Ð²Ð¸Ð¹",
        "hdr_graph": "ÐÐ¾Ð±ÑÐ´Ð¾Ð²Ð° Ð³ÑÐ°ÑÑÐºÑÐ²",
        "hdr_prog": "ÐÑÐ¾Ð³ÑÐ°Ð¼ÑÑÑ",
        "hdr_dates": "ÐÐ±ÑÐ¸ÑÐ»ÐµÐ½Ð½Ñ Ð´Ð°Ñ",
        "hdr_curr": "ÐÐ°Ð»ÑÑÐ°",
        "btn_history": "ÐÑÑÐ¾ÑÑÑ",
        "btn_clear_history": "ÐÑÐ¸ÑÑÐ¸ÑÐ¸ ÑÑÑÐ¾ÑÑÑ",
        "err": "ÐÐ¾Ð¼Ð¸Ð»ÐºÐ°",
        "currency_amount": "Ð¡ÑÐ¼Ð°",
        "currency_convert": "ÐÐ¾Ð½Ð²ÐµÑÑÑÐ²Ð°ÑÐ¸",
        "currency_fetching": "ÐÐ°Ð²Ð°Ð½ÑÐ°Ð¶ÐµÐ½Ð½Ñ ÐºÑÑÑÑÐ²â¦",
        "currency_no_internet": "ÐÐµÐ¼Ð°Ñ ÑÐ½ÑÐµÑÐ½ÐµÑÑ, ÑÐ¿ÑÐ¾Ð±ÑÐ¹ÑÐµ Ð¿ÑÐ·Ð½ÑÑÐµ",
        "currency_rates": "ÐÑÑÑÐ¸ ÐÐ¦Ð: {date}",
        "settings_language": "ÐÐ¾Ð²Ð°",
        "settings_title": "ÐÐ°Ð»Ð°ÑÑÑÐ²Ð°Ð½Ð½Ñ",
        "settings_creator": "Ð¢Ð²Ð¾ÑÐµÑÑ:",
        "settings_version": "ÐÐµÑÑÑÑ:",
        "settings_theme": "Ð¢ÐµÐ¼Ð°",
        "settings_theme_system": "ÐÐ²ÑÐ¾ (ÑÐ¸ÑÑÐµÐ¼Ð°)",
        "settings_theme_light": "Ð¡Ð²ÑÑÐ»Ð°",
        "settings_theme_dark": "Ð¢ÐµÐ¼Ð½Ð°",
        "settings_theme_system_state": "Ð¡Ð¸ÑÑÐµÐ¼Ð°: {mode}",
        "settings_note": "ÐÐ°Ð»Ð°ÑÑÑÐ²Ð°Ð½Ð½Ñ Ð·Ð±ÐµÑÑÐ³Ð°ÑÑÑÑÑ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐ½Ð¾.",
    },
    "ru": {
        "app_title": "ÐÐ°Ð»ÑÐºÑÐ»ÑÑÐ¾Ñ",
        "tab_std": "Ð¡ÑÐ´",
        "tab_sci": "ÐÐ°ÑÑ.",
        "tab_graph": "ÐÑÐ°Ñ",
        "tab_prog": "Dev",
        "tab_dates": "ÐÐ°ÑÑ",
        "tab_curr": "ÐÐ°Ð».",
        "hdr_std": "Ð¡ÑÐ°Ð½Ð´Ð°ÑÑÐ½ÑÐ¹",
        "hdr_sci": "ÐÐ°ÑÑÐ½ÑÐ¹",
        "hdr_graph": "ÐÐ¾ÑÑÑÐ¾ÐµÐ½Ð¸Ðµ Ð³ÑÐ°ÑÐ¸ÐºÐ¾Ð²",
        "hdr_prog": "ÐÑÐ¾Ð³ÑÐ°Ð¼Ð¼Ð¸ÑÑ",
        "hdr_dates": "Ð Ð°ÑÑÑÑ Ð´Ð°Ñ",
        "hdr_curr": "ÐÐ°Ð»ÑÑÐ°",
        "btn_history": "ÐÑÑÐ¾ÑÐ¸Ñ",
        "btn_clear_history": "ÐÑÐ¸ÑÑÐ¸ÑÑ Ð¸ÑÑÐ¾ÑÐ¸Ñ",
        "err": "ÐÑÐ¸Ð±ÐºÐ°",
        "currency_amount": "Ð¡ÑÐ¼Ð¼Ð°",
        "currency_convert": "ÐÐ¾Ð½Ð²ÐµÑÑÐ¸ÑÐ¾Ð²Ð°ÑÑ",
        "currency_fetching": "ÐÐ°Ð³ÑÑÐ·ÐºÐ° ÐºÑÑÑÐ¾Ð²â¦",
        "currency_no_internet": "ÐÐµÑ Ð¸Ð½ÑÐµÑÐ½ÐµÑÐ°, Ð¿Ð¾Ð¿ÑÐ¾Ð±ÑÐ¹ÑÐµ Ð¿Ð¾Ð·Ð¶Ðµ",
        "currency_rates": "ÐÑÑÑÑ ÐÐ¦Ð: {date}",
        "settings_language": "Ð¯Ð·ÑÐº",
        "settings_title": "ÐÐ°ÑÑÑÐ¾Ð¹ÐºÐ¸",
        "settings_creator": "Ð¡Ð¾Ð·Ð´Ð°ÑÐµÐ»Ñ:",
        "settings_version": "ÐÐµÑÑÐ¸Ñ:",
        "settings_theme": "Ð¢ÐµÐ¼Ð°",
        "settings_theme_system": "ÐÐ²ÑÐ¾ (ÑÐ¸ÑÑÐµÐ¼Ð°)",
        "settings_theme_light": "Ð¡Ð²ÐµÑÐ»Ð°Ñ",
        "settings_theme_dark": "Ð¢ÑÐ¼Ð½Ð°Ñ",
        "settings_theme_system_state": "Ð¡Ð¸ÑÑÐµÐ¼Ð°: {mode}",
        "settings_note": "ÐÐ°ÑÑÑÐ¾Ð¹ÐºÐ¸ ÑÐ¾ÑÑÐ°Ð½ÑÑÑÑÑ Ð°Ð²ÑÐ¾Ð¼Ð°ÑÐ¸ÑÐµÑÐºÐ¸.",
    },
}


class ExprPad(ctk.CTkFrame):
    def __init__(
        self,
        master: Any,
        *,
        scientific: bool = False,
        history_name: str = "standard",
        t: Callable[[str], str] | None = None,
    ) -> None:
        super().__init__(master)
        self._t = t or (lambda s: s)
        self._expr = ""
        self._display = tk.StringVar(value="0")
        self._history_store = HistoryStore(history_name)
        self._history: list[str] = self._history_store.load()[-50:]

        names = {"pi": math.pi, "e": math.e}
        funcs: dict[str, Callable[..., float]] = {
            "sqrt": math.sqrt,
            "sin": math.sin,
            "cos": math.cos,
            "tan": math.tan,
            "asin": math.asin,
            "acos": math.acos,
            "atan": math.atan,
            "log": lambda x, b=10.0: math.log(x, b),
            "ln": math.log,
            "abs": abs,
        }
        self._evaluator = SafeEvaluator(names=names, funcs=funcs if scientific else {})

        self.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 8))
        header.grid_columnconfigure(0, weight=1)

        self._entry = ctk.CTkEntry(header, textvariable=self._display, justify="right")
        self._entry.grid(row=0, column=0, sticky="ew")
        self._entry.configure(state="readonly")

        ctk.CTkButton(header, text=self._t("btn_history"), width=90, command=self._toggle_history).grid(
            row=0, column=1, padx=(10, 0)
        )

        self._history_frame = ctk.CTkFrame(self)
        self._history_frame.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 8))
        self._history_frame.grid_columnconfigure(0, weight=1)
        self._history_visible = False
        self._history_frame.grid_remove()

        self._history_box = ctk.CTkTextbox(self._history_frame, height=110)
        self._history_box.grid(row=0, column=0, sticky="ew")
        self._history_box.configure(state="disabled")

        ctk.CTkButton(self._history_frame, text=self._t("btn_clear_history"), command=self._clear_history).grid(
            row=0, column=1, padx=(10, 0)
        )
        self._refresh_history_box()

        self._btns = ctk.CTkFrame(self)
        self._btns.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.grid_rowconfigure(2, weight=1)

        cols = 5 if scientific else 4
        for c in range(cols):
            self._btns.grid_columnconfigure(c, weight=1, uniform="c")
        for r in range(6 if scientific else 6):
            self._btns.grid_rowconfigure(r, weight=1, uniform="r")

        def add(text: str, r: int, c: int, *, cs: int = 1) -> None:
            ctk.CTkButton(self._btns, text=text, command=lambda t=text: self._on(t)).grid(
                row=r, column=c, columnspan=cs, sticky="nsew", padx=6, pady=6
            )

        if scientific:
            add("sin(", 0, 0)
            add("cos(", 0, 1)
            add("tan(", 0, 2)
            add("sqrt(", 0, 3)
            add("C", 0, 4)

            add("pi", 1, 0)
            add("e", 1, 1)
            add("(", 1, 2)
            add(")", 1, 3)
            add("â«", 1, 4)

            add("7", 2, 0)
            add("8", 2, 1)
            add("9", 2, 2)
            add("Ã·", 2, 3)
            add("^", 2, 4)

            add("4", 3, 0)
            add("5", 3, 1)
            add("6", 3, 2)
            add("Ã", 3, 3)
            add("%", 3, 4)

            add("1", 4, 0)
            add("2", 4, 1)
            add("3", 4, 2)
            add("-", 4, 3)
            add("ln(", 4, 4)

            add("0", 5, 0, cs=2)
            add(".", 5, 2)
            add("+", 5, 3)
            add("=", 5, 4)
        else:
            add("C", 0, 0)
            add("â«", 0, 1)
            add("(", 0, 2)
            add(")", 0, 3)

            add("7", 1, 0)
            add("8", 1, 1)
            add("9", 1, 2)
            add("Ã·", 1, 3)

            add("4", 2, 0)
            add("5", 2, 1)
            add("6", 2, 2)
            add("Ã", 2, 3)

            add("1", 3, 0)
            add("2", 3, 1)
            add("3", 3, 2)
            add("-", 3, 3)

            add("0", 4, 0, cs=2)
            add(".", 4, 2)
            add("+", 4, 3)

            add("=", 5, 0, cs=4)

        self._scientific_keys = scientific

    def handle_key(self, key: str) -> None:
        if key in {"<Return>", "<KP_Enter>"}:
            self._on("=")
            return
        if key == "<Escape>":
            self._on("C")
            return
        if key == "<BackSpace>":
            self._on("â«")
            return

        if len(key) == 1 and key in "0123456789.+-*/()":
            self._on(key)
            return

        if self._scientific_keys and key in {"^", "%"}:
            self._on(key)
            return

    def _set_display(self, s: str) -> None:
        self._display.set(s if s else "0")

    def _on(self, t: str) -> None:
        if t == "C":
            self._expr = ""
            self._set_display("0")
            return

        if t == "â«":
            self._expr = self._expr[:-1]
            self._set_display(self._expr)
            return

        if t == "=":
            self._evaluate()
            return

        mapped = {"Ã": "*", "Ã·": "/", "^": "**"}.get(t, t)
        self._expr += mapped
        self._set_display(self._expr)

    def _evaluate(self) -> None:
        expr = self._expr.strip()
        if not expr:
            self._set_display("0")
            return

        try:
            val = self._evaluator.eval(expr)
        except Exception:
            self._expr = ""
            self._set_display(self._t("err"))
            return

        text = fmt_number(val)
        self._append_history(expr, text)
        self._expr = text
        self._set_display(text)

    def _append_history(self, expr: str, result: str) -> None:
        line = f"{expr} = {result}"
        self._history.append(line)
        if len(self._history) > 50:
            self._history = self._history[-50:]
        self._history_store.save(self._history)
        self._refresh_history_box()

    def _clear_history(self) -> None:
        self._history = []
        self._history_store.save(self._history)
        self._refresh_history_box()

    def _toggle_history(self) -> None:
        self._history_visible = not self._history_visible
        if self._history_visible:
            self._history_frame.grid()
        else:
            self._history_frame.grid_remove()

    def _refresh_history_box(self) -> None:
        self._history_box.configure(state="normal")
        self._history_box.delete("1.0", "end")
        self._history_box.insert("1.0", "\n".join(reversed(self._history)) + ("\n" if self._history else ""))
        self._history_box.configure(state="disabled")


class ProgrammerTab(ctk.CTkFrame):
    def __init__(self, master: Any, *, t: Callable[[str], str] | None = None) -> None:
        super().__init__(master)
        self._t = t or (lambda s: s)
        self.grid_columnconfigure(0, weight=1)

        self._in_var = tk.StringVar(value="42")
        self._base_var = tk.StringVar(value="10")

        top = ctk.CTkFrame(self)
        top.grid(row=0, column=0, sticky="ew", padx=12, pady=12)
        top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(top, text="Liczba").grid(row=0, column=0, sticky="w")
        ctk.CTkEntry(top, textvariable=self._in_var).grid(row=1, column=0, sticky="ew", pady=(4, 0))

        ctk.CTkLabel(top, text="Podstawa wejÅcia").grid(row=0, column=1, sticky="w", padx=(12, 0))
        ctk.CTkOptionMenu(top, values=["2", "8", "10", "16"], variable=self._base_var).grid(
            row=1, column=1, sticky="w", padx=(12, 0), pady=(4, 0)
        )

        ctk.CTkButton(top, text="Konwertuj", command=self._convert).grid(row=1, column=2, padx=(12, 0), pady=(4, 0))

        self._out = ctk.CTkTextbox(self, height=200)
        self._out.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.grid_rowconfigure(1, weight=1)

        ops = ctk.CTkFrame(self)
        ops.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 12))

        self._op_a = tk.StringVar(value="5")
        self._op_b = tk.StringVar(value="3")
        self._op_out = tk.StringVar(value="")

        ctk.CTkEntry(ops, textvariable=self._op_a, width=90).grid(row=0, column=0, padx=(0, 8), pady=8)
        ctk.CTkEntry(ops, textvariable=self._op_b, width=90).grid(row=0, column=1, padx=(0, 12), pady=8)
        ctk.CTkButton(ops, text="A & B", command=lambda: self._bitop("&")).grid(row=0, column=2, padx=6, pady=8)
        ctk.CTkButton(ops, text="A | B", command=lambda: self._bitop("|")).grid(row=0, column=3, padx=6, pady=8)
        ctk.CTkButton(ops, text="A ^ B", command=lambda: self._bitop("^")).grid(row=0, column=4, padx=6, pady=8)
        ctk.CTkButton(ops, text="A << B", command=lambda: self._bitop("<<")).grid(row=0, column=5, padx=6, pady=8)
        ctk.CTkButton(ops, text="A >> B", command=lambda: self._bitop(">>")).grid(row=0, column=6, padx=6, pady=8)
        ctk.CTkButton(ops, text="~A", command=lambda: self._bitop("~")).grid(row=0, column=7, padx=6, pady=8)
        ctk.CTkLabel(ops, textvariable=self._op_out).grid(row=0, column=8, sticky="w", padx=(12, 0))

        self._convert()

    def _convert(self) -> None:
        self._out.configure(state="normal")
        self._out.delete("1.0", "end")
        try:
            base = int(self._base_var.get())
            n = int(self._in_var.get().strip(), base)
        except Exception:
            self._out.insert("1.0", ("BÅÄd wejÅcia.\n" if self._t("err") == "BÅÄd" else "Invalid input.\n"))
            self._out.configure(state="disabled")
            return

        lines = [
            f"DEC: {n}",
            f"HEX: {hex(n)}",
            f"OCT: {oct(n)}",
            f"BIN: {bin(n)}",
        ]
        self._out.insert("1.0", "\n".join(lines) + "\n")
        self._out.configure(state="disabled")

    def _bitop(self, op: str) -> None:
        try:
            a = int(self._op_a.get().strip(), 0)
            b = int(self._op_b.get().strip(), 0)
            if op == "&":
                r = a & b
            elif op == "|":
                r = a | b
            elif op == "^":
                r = a ^ b
            elif op == "<<":
                r = a << b
            elif op == ">>":
                r = a >> b
            elif op == "~":
                r = ~a
            else:
                return
            self._op_out.set(f"= {r}  (hex {hex(r)})")
        except Exception:
            self._op_out.set(self._t("err"))


class DatesTab(ctk.CTkFrame):
    def __init__(self, master: Any, *, t: Callable[[str], str] | None = None) -> None:
        super().__init__(master)
        self._t = t or (lambda s: s)
        self.grid_columnconfigure(0, weight=1)

        self._a = tk.StringVar(value=date.today().isoformat())
        self._b = tk.StringVar(value=date.today().isoformat())
        self._days = tk.StringVar(value="7")
        self._out = tk.StringVar(value="")

        box = ctk.CTkFrame(self)
        box.grid(row=0, column=0, sticky="ew", padx=12, pady=12)
        box.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(box, text="Data A (YYYY-MM-DD)").grid(row=0, column=0, sticky="w")
        ctk.CTkEntry(box, textvariable=self._a).grid(row=0, column=1, sticky="ew", padx=(12, 0))

        ctk.CTkLabel(box, text="Data B (YYYY-MM-DD)").grid(row=1, column=0, sticky="w", pady=(10, 0))
        ctk.CTkEntry(box, textvariable=self._b).grid(row=1, column=1, sticky="ew", padx=(12, 0), pady=(10, 0))

        ctk.CTkButton(box, text="RÃ³Å¼nica AâB", command=self._diff).grid(row=2, column=0, pady=(12, 0), sticky="w")

        add = ctk.CTkFrame(self)
        add.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))
        add.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(add, text="Dodaj dni do A").grid(row=0, column=0, sticky="w")
        ctk.CTkEntry(add, textvariable=self._days, width=120).grid(row=0, column=1, sticky="w", padx=(12, 0))
        ctk.CTkButton(add, text="Policz", command=self._add_days).grid(row=0, column=2, padx=(12, 0))

        ctk.CTkLabel(self, textvariable=self._out, justify="left").grid(row=2, column=0, sticky="w", padx=12, pady=(0, 12))

        self._diff()

    @staticmethod
    def _parse(s: str) -> date:
        return datetime.strptime(s.strip(), "%Y-%m-%d").date()

    def _diff(self) -> None:
        try:
            a = self._parse(self._a.get())
            b = self._parse(self._b.get())
            d = (b - a).days
            self._out.set(f"RÃ³Å¼nica B - A: {d} dni\n|RÃ³Å¼nica|: {abs(d)} dni")
        except Exception:
            self._out.set(
                "BÅÄd formatu daty. UÅ¼yj YYYY-MM-DD."
                if self._t("err") == "BÅÄd"
                else "Invalid date format. Use YYYY-MM-DD."
            )

    def _add_days(self) -> None:
        try:
            a = self._parse(self._a.get())
            n = int(self._days.get().strip())
            r = a + timedelta(days=n)
            self._out.set(f"A + {n} dni = {r.isoformat()}")
        except Exception:
            self._out.set(self._t("err"))


@dataclass(frozen=True)
class Rates:
    base: str
    ts: datetime
    rates: dict[str, float]


class SettingsWindow(ctk.CTkToplevel):
    def __init__(self, app: "CalculatorApp") -> None:
        super().__init__(app)
        self._app = app
        try:
            if getattr(app, "_icon_img", None) is not None:  # noqa: SLF001
                self.iconphoto(True, app._icon_img)  # type: ignore[attr-defined]  # noqa: SLF001
        except Exception:
            pass
        self.title(app._t("settings_title"))
        self.resizable(False, False)
        self.attributes("-topmost", True)

        self.grid_columnconfigure(0, weight=1)

        box = ctk.CTkFrame(self)
        box.grid(row=0, column=0, sticky="ew", padx=12, pady=12)
        box.grid_columnconfigure(1, weight=1)

        lang_var = tk.StringVar(value=app._lang)  # noqa: SLF001
        values = ["pl", "en", "de", "fr", "es", "it", "pt", "nl", "cs", "sk", "uk", "ru"]
        labels = {
            "pl": app._t("settings_lang_pl"),
            "en": app._t("settings_lang_en"),
            "de": app._t("settings_lang_de"),
            "fr": app._t("settings_lang_fr"),
            "es": app._t("settings_lang_es"),
            "it": app._t("settings_lang_it"),
            "pt": app._t("settings_lang_pt"),
            "nl": app._t("settings_lang_nl"),
            "cs": app._t("settings_lang_cs"),
            "sk": app._t("settings_lang_sk"),
            "uk": app._t("settings_lang_uk"),
            "ru": app._t("settings_lang_ru"),
        }

        ctk.CTkLabel(box, text=app._t("settings_language")).grid(row=0, column=0, sticky="w")
        menu = ctk.CTkOptionMenu(
            box,
            values=values,
            variable=lang_var,
            command=lambda v: self._on_lang(v, labels),
            dynamic_resizing=False,
        )
        menu.grid(row=0, column=1, sticky="w", padx=(12, 0))

        self._friendly = ctk.CTkLabel(box, text=labels.get(lang_var.get(), lang_var.get()))
        self._friendly.grid(row=0, column=2, sticky="w", padx=(12, 0))

        # Theme / appearance
        theme_var = tk.StringVar(value=app._appearance)  # noqa: SLF001
        theme_values = ["system", "light", "dark"]
        theme_labels = {
            "system": app._t("settings_theme_system"),
            "light": app._t("settings_theme_light"),
            "dark": app._t("settings_theme_dark"),
        }

        ctk.CTkLabel(box, text=app._t("settings_theme")).grid(row=1, column=0, sticky="w", pady=(12, 0))
        theme_menu = ctk.CTkOptionMenu(
            box,
            values=theme_values,
            variable=theme_var,
            command=lambda v: self._on_theme(v, theme_labels),
            dynamic_resizing=False,
        )
        theme_menu.grid(row=1, column=1, sticky="w", padx=(12, 0), pady=(12, 0))

        self._theme_friendly = ctk.CTkLabel(box, text=theme_labels.get(theme_var.get(), theme_var.get()))
        self._theme_friendly.grid(row=1, column=2, sticky="w", padx=(12, 0), pady=(12, 0))

        self._system_state = tk.StringVar(value="")
        self._system_state_label = ctk.CTkLabel(self, textvariable=self._system_state)
        self._system_state_label.grid(row=1, column=0, sticky="w", padx=12)

        info = ctk.CTkFrame(self, fg_color="transparent")
        info.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 6))
        info.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(info, text=app._t("settings_creator")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(info, text="Eksemekse-dev").grid(row=0, column=1, sticky="w", padx=(8, 0))

        ctk.CTkLabel(info, text=app._t("settings_version")).grid(row=1, column=0, sticky="w", pady=(6, 0))
        ctk.CTkLabel(info, text="1.0.0").grid(row=1, column=1, sticky="w", padx=(8, 0), pady=(6, 0))

        ctk.CTkLabel(self, text=app._t("settings_note")).grid(row=3, column=0, sticky="w", padx=12, pady=(0, 12))

        self.update_idletasks()
        self._center_on_parent()
        self._refresh_system_state()

    def _on_lang(self, lang: str, labels: dict[str, str]) -> None:
        self._app.set_language(lang)
        self.title(self._app._t("settings_title"))
        self._friendly.configure(text=labels.get(lang, lang))

    def _on_theme(self, mode: str, labels: dict[str, str]) -> None:
        self._app.set_appearance(mode)
        self._theme_friendly.configure(text=labels.get(mode, mode))
        self._refresh_system_state()

    def _refresh_system_state(self) -> None:
        # Show system state only when in automatic mode.
        if getattr(self._app, "_appearance", "system") != "system":  # noqa: SLF001
            self._system_state.set("")
            return
        try:
            mode = ctk.get_appearance_mode()  # "Dark" / "Light"
        except Exception:
            mode = "?"
        self._system_state.set(self._app._t("settings_theme_system_state").format(mode=mode))  # noqa: SLF001
        self.after(1000, self._refresh_system_state)

    def _center_on_parent(self) -> None:
        try:
            self._app.update_idletasks()
            px = self._app.winfo_rootx()
            py = self._app.winfo_rooty()
            pw = self._app.winfo_width()
            ph = self._app.winfo_height()
            w = self.winfo_width()
            h = self.winfo_height()
            x = px + (pw - w) // 2
            y = py + (ph - h) // 2
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass


class CurrencyTab(ctk.CTkFrame):
    def __init__(self, master: Any, *, t: Callable[[str], str] | None = None) -> None:
        super().__init__(master)
        self._t = t or (lambda s: s)
        self.grid_columnconfigure(0, weight=1)

        self._amount = tk.StringVar(value="100")
        self._from = tk.StringVar(value="PLN")
        self._to = tk.StringVar(value="EUR")
        self._status = tk.StringVar(value=self._t("currency_fetching"))
        self._result = tk.StringVar(value="")
        self._rate_info = tk.StringVar(value="")

        self._rates: Rates | None = None

        box = ctk.CTkFrame(self)
        box.grid(row=0, column=0, sticky="ew", padx=12, pady=12)
        for i in range(5):
            box.grid_columnconfigure(i, weight=1)

        ctk.CTkLabel(box, text=self._t("currency_amount")).grid(row=0, column=0, sticky="w")
        ctk.CTkEntry(box, textvariable=self._amount).grid(row=1, column=0, sticky="ew", pady=(4, 0))

        self._from_menu = ctk.CTkOptionMenu(box, values=["PLN", "EUR", "USD"], variable=self._from)
        self._from_menu.grid(row=1, column=1, sticky="ew", padx=(12, 0), pady=(4, 0))

        ctk.CTkLabel(box, text="â").grid(row=1, column=2, padx=12, pady=(4, 0))

        self._to_menu = ctk.CTkOptionMenu(box, values=["PLN", "EUR", "USD"], variable=self._to)
        self._to_menu.grid(row=1, column=3, sticky="ew", padx=(0, 12), pady=(4, 0))

        ctk.CTkButton(box, text=self._t("currency_convert"), command=self._convert).grid(
            row=1, column=4, sticky="ew", pady=(4, 0)
        )

        ctk.CTkLabel(self, textvariable=self._status).grid(row=1, column=0, sticky="w", padx=12)
        ctk.CTkLabel(self, textvariable=self._result, font=ctk.CTkFont(size=18, weight="bold")).grid(
            row=2, column=0, sticky="w", padx=12, pady=(6, 12)
        )
        ctk.CTkLabel(self, textvariable=self._rate_info).grid(row=3, column=0, sticky="w", padx=12, pady=(0, 12))

        self._fetch_async()

    def _fetch_async(self) -> None:
        def worker() -> None:
            try:
                r = self._fetch_ecb_rates()
                self.after(0, lambda: self._set_rates(r))
            except Exception:
                self.after(0, self._set_no_internet)

        threading.Thread(target=worker, daemon=True).start()

    def _set_no_internet(self) -> None:
        self._rates = None
        self._status.set(self._t("currency_no_internet"))
        self._result.set("")
        self._rate_info.set("")

    def _set_rates(self, r: Rates) -> None:
        self._rates = r
        codes = sorted(r.rates.keys())
        if "EUR" not in codes:
            codes.insert(0, "EUR")
        for code in ["PLN", "USD", "EUR"]:
            if code in codes:
                codes.remove(code)
                codes.insert(0, code)
        self._from_menu.configure(values=codes)
        self._to_menu.configure(values=codes)
        self._status.set(self._t("currency_rates").format(date=r.ts.strftime("%Y-%m-%d")))
        self._convert()

    @staticmethod
    def _fetch_ecb_rates() -> Rates:
        url = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = resp.read()
        root = ET.fromstring(data)
        ns = {"gesmes": "http://www.gesmes.org/xml/2002-08-01", "def": "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"}
        cube = root.find(".//def:Cube/def:Cube", ns)
        if cube is None:
            raise RuntimeError("no cube")
        ts = datetime.fromisoformat(cube.attrib["time"])
        rates: dict[str, float] = {"EUR": 1.0}
        for child in cube.findall("def:Cube", ns):
            c = child.attrib.get("currency")
            r = child.attrib.get("rate")
            if not c or not r:
                continue
            rates[c.upper()] = float(r)
        return Rates(base="EUR", ts=ts, rates=rates)

    def _convert(self) -> None:
        if not self._rates:
            self._result.set("")
            self._rate_info.set("")
            return
        try:
            amt = float(self._amount.get().strip().replace(",", "."))
            f = self._from.get().upper()
            t = self._to.get().upper()
            rates = self._rates.rates
            if f not in rates or t not in rates:
                raise ValueError("code")
            eur = amt / rates[f]
            out = eur * rates[t]
            self._result.set(f"{fmt_number(out)} {t}")
            rate = (1.0 / rates[f]) * rates[t]
            self._rate_info.set(f"1 {f} = {fmt_number(rate)} {t} (ECB {self._rates.ts.strftime('%Y-%m-%d')})")
        except Exception:
            self._result.set(self._t("err"))
            self._rate_info.set("")


class GraphTab(ctk.CTkFrame):
    def __init__(self, master: Any, *, t: Callable[[str], str] | None = None) -> None:
        super().__init__(master)
        self._t = t or (lambda s: s)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._expr = tk.StringVar(value="sin(x)")
        self._xmin = tk.StringVar(value="-10")
        self._xmax = tk.StringVar(value="10")
        self._status = tk.StringVar(value="")

        top = ctk.CTkFrame(self)
        top.grid(row=0, column=0, sticky="ew", padx=12, pady=12)
        for i in range(8):
            top.grid_columnconfigure(i, weight=1)

        ctk.CTkLabel(top, text="f(x) =").grid(row=0, column=0, sticky="w")
        ctk.CTkEntry(top, textvariable=self._expr).grid(row=0, column=1, columnspan=3, sticky="ew", padx=(8, 0))
        ctk.CTkLabel(top, text="x od").grid(row=0, column=4, padx=(12, 0))
        ctk.CTkEntry(top, textvariable=self._xmin, width=80).grid(row=0, column=5, padx=(8, 0))
        ctk.CTkLabel(top, text="do").grid(row=0, column=6, padx=(12, 0))
        ctk.CTkEntry(top, textvariable=self._xmax, width=80).grid(row=0, column=7, padx=(8, 0))

        ctk.CTkButton(self, text="Rysuj", command=self._plot).grid(row=1, column=0, sticky="w", padx=12, pady=(0, 6))
        ctk.CTkLabel(self, textvariable=self._status).grid(row=1, column=0, sticky="e", padx=12, pady=(0, 6))

        self._canvas_holder = ctk.CTkFrame(self)
        self._canvas_holder.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self._canvas_holder.grid_rowconfigure(0, weight=1)
        self._canvas_holder.grid_columnconfigure(0, weight=1)

        self._mpl = None
        self._plot()

    def _plot(self) -> None:
        try:
            import matplotlib

            matplotlib.use("TkAgg")
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            from matplotlib.figure import Figure
        except Exception:
            self._status.set("Brak matplotlib. Zainstaluj: pip install matplotlib" if self._t("err") == "BÅÄd" else "Missing matplotlib. Install: pip install matplotlib")
            return

        try:
            xmin = float(self._xmin.get().strip().replace(",", "."))
            xmax = float(self._xmax.get().strip().replace(",", "."))
            if xmax <= xmin:
                raise ValueError("range")
        except Exception:
            self._status.set("BÅÄdny zakres x." if self._t("err") == "BÅÄd" else "Invalid x range.")
            return

        expr = self._expr.get().strip()
        names = {"pi": math.pi, "e": math.e}
        funcs = {
            "sin": math.sin,
            "cos": math.cos,
            "tan": math.tan,
            "sqrt": math.sqrt,
            "ln": math.log,
            "log": lambda x, b=10.0: math.log(x, b),
            "abs": abs,
        }
        evaluator = SafeEvaluator(names=names, funcs=funcs)

        xs: list[float] = []
        ys: list[float] = []
        steps = 600
        for i in range(steps + 1):
            x = xmin + (xmax - xmin) * (i / steps)
            try:
                y = evaluator.eval(expr.replace("x", f"({x})"))
                if math.isfinite(y):
                    xs.append(x)
                    ys.append(y)
            except Exception:
                continue

        if not xs:
            self._status.set("Nie da siÄ narysowaÄ (bÅÄd wyraÅ¼enia)." if self._t("err") == "BÅÄd" else "Cannot plot (expression error).")
            return

        fig = Figure(figsize=(5, 3), dpi=100)
        ax = fig.add_subplot(111)
        ax.plot(xs, ys)
        ax.grid(True, alpha=0.3)
        ax.set_title("Wykres")

        for w in self._canvas_holder.winfo_children():
            w.destroy()

        canvas = FigureCanvasTkAgg(fig, master=self._canvas_holder)
        canvas.draw()
        canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        self._status.set("")


class CalculatorApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_default_color_theme("blue")
        self._config = ConfigStore()
        self._lang = self._config.load_lang()
        self._appearance = self._config.load_appearance()
        self._apply_appearance()

        self._icon_img: tk.PhotoImage | None = None
        self._apply_icon()

        self.title(self._t("app_title"))
        self.geometry("440x520")
        self.minsize(380, 480)

        self._tabs: ctk.CTkTabview | None = None
        self._active_pad: ExprPad | None = None
        self._bind_global_keys()
        self._build_ui()

    def _t(self, key: str) -> str:
        # Fallback chain: selected language â English â key
        return (
            TRANSLATIONS.get(self._lang, {}).get(key)
            or TRANSLATIONS.get("en", {}).get(key)
            or TRANSLATIONS["pl"].get(key, key)
        )

    def set_language(self, lang: str) -> None:
        if lang not in {"pl", "en", "de", "fr", "es", "it", "pt", "nl", "cs", "sk", "uk", "ru"}:
            return
        if lang == self._lang:
            return
        self._lang = lang
        self._config.save_lang(lang)
        self.title(self._t("app_title"))
        self._rebuild_ui()

    def set_appearance(self, mode: str) -> None:
        if mode not in {"system", "light", "dark"}:
            return
        if mode == self._appearance:
            return
        self._appearance = mode
        self._config.save_appearance(mode)
        self._apply_appearance()

    def _apply_appearance(self) -> None:
        # System theme is read on supported platforms when using "System".
        if self._appearance == "dark":
            ctk.set_appearance_mode("Dark")
        elif self._appearance == "light":
            ctk.set_appearance_mode("Light")
        else:
            ctk.set_appearance_mode("System")

    def _apply_icon(self) -> None:
        # Linux/macOS: PNG via iconphoto works well.
        # Windows: taskbar/title icon often needs .ico via iconbitmap.
        try:
            icon_png = _asset_path("ikona-kalkulator.png")
            if icon_png.exists():
                self._icon_img = tk.PhotoImage(file=str(icon_png))
                self.iconphoto(True, self._icon_img)

            if sys.platform.startswith("win"):
                icon_ico = _asset_path("ikona-kalkulator.ico")
                if icon_ico.exists():
                    try:
                        self.iconbitmap(str(icon_ico))
                    except Exception:
                        pass
        except Exception:
            self._icon_img = None

    def _rebuild_ui(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self._tabs = None
        self._active_pad = None
        self._build_ui()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        topbar = ctk.CTkFrame(self, fg_color="transparent")
        topbar.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))
        topbar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(topbar, text=self._t("app_title"), font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, sticky="w"
        )
        ctk.CTkButton(topbar, text="â", width=36, command=self._open_settings).grid(row=0, column=1, sticky="e")

        tabs = ctk.CTkTabview(self, command=self._on_tab_changed)
        tabs.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self._tabs = tabs

        # KrÃ³tkie nazwy tabÃ³w, Å¼eby nie ucinaÅo przy maÅej szerokoÅci okna.
        t_std = tabs.add(self._t("tab_std"))
        t_sci = tabs.add(self._t("tab_sci"))
        t_graph = tabs.add(self._t("tab_graph"))
        t_prog = tabs.add(self._t("tab_prog"))
        t_dates = tabs.add(self._t("tab_dates"))
        t_curr = tabs.add(self._t("tab_curr"))

        def wrap(tab: Any, title: str, make_widget: Callable[[Any], ctk.CTkBaseClass]) -> ctk.CTkBaseClass:
            container = ctk.CTkFrame(tab, fg_color="transparent")
            container.pack(fill="both", expand=True)
            container.grid_columnconfigure(0, weight=1)
            container.grid_rowconfigure(1, weight=1)

            ctk.CTkLabel(container, text=title, font=ctk.CTkFont(size=16, weight="bold")).grid(
                row=0, column=0, sticky="w", padx=12, pady=(10, 0)
            )

            widget = make_widget(container)
            widget.grid(row=1, column=0, sticky="nsew", padx=0, pady=(8, 0))
            return widget

        std_pad = wrap(
            t_std,
            self._t("hdr_std"),
            lambda parent: ExprPad(parent, scientific=False, history_name="standard", t=self._t),
        )
        sci_pad = wrap(
            t_sci,
            self._t("hdr_sci"),
            lambda parent: ExprPad(parent, scientific=True, history_name="scientific", t=self._t),
        )
        wrap(t_graph, self._t("hdr_graph"), lambda parent: GraphTab(parent, t=self._t))
        wrap(t_prog, self._t("hdr_prog"), lambda parent: ProgrammerTab(parent, t=self._t))
        wrap(t_dates, self._t("hdr_dates"), lambda parent: DatesTab(parent, t=self._t))
        wrap(t_curr, self._t("hdr_curr"), lambda parent: CurrencyTab(parent, t=self._t))

        self._active_pad = std_pad if isinstance(std_pad, ExprPad) else None
        self.after(0, self._on_tab_changed)

    def _bind_global_keys(self) -> None:
        self.bind("<Return>", lambda _e: self._route_key("<Return>"))
        self.bind("<KP_Enter>", lambda _e: self._route_key("<KP_Enter>"))
        self.bind("<Escape>", lambda _e: self._route_key("<Escape>"))
        self.bind("<BackSpace>", lambda _e: self._route_key("<BackSpace>"))
        for ch in "0123456789.+-*/()^%":
            self.bind(ch, lambda _e, c=ch: self._route_key(c))

    def _route_key(self, key: str) -> None:
        if self._active_pad is not None:
            self._active_pad.handle_key(key)

    def _on_tab_changed(self) -> None:
        if self._tabs is None:
            return
        selected = self._tabs.get()
        if selected == self._t("tab_std"):
            self._active_pad = self._find_pad_in_tab(self._tabs.tab(self._t("tab_std")))
        elif selected == self._t("tab_sci"):
            self._active_pad = self._find_pad_in_tab(self._tabs.tab(self._t("tab_sci")))
        else:
            self._active_pad = None

    def _open_settings(self) -> None:
        SettingsWindow(self)

    @staticmethod
    def _find_pad_in_tab(tab_frame: Any) -> ExprPad | None:
        # We wrapped content in a container; search descendants.
        stack = list(tab_frame.winfo_children())
        while stack:
            w = stack.pop()
            if isinstance(w, ExprPad):
                return w
            try:
                stack.extend(w.winfo_children())
            except Exception:
                pass
        return None


def main() -> None:
    app = CalculatorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
