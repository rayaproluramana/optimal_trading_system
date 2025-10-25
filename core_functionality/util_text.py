"""
Text Utilities for Cross-Platform Unicode Handling

Handles Unicode rendering issues across different platforms and encodings.
"""

import os
import sys

BULLET = "•"
DASH = "–"

def _is_stdout_utf8():
    """Check if stdout supports UTF-8 encoding."""
    enc = getattr(sys.stdout, "encoding", None) or ""
    return "utf" in enc.lower()

def safe_glyphs(s: str) -> str:
    """
    Replace Unicode glyphs with ASCII alternatives if stdout doesn't support UTF-8.
    
    Args:
        s: String with potential Unicode characters
        
    Returns:
        String with safe glyphs for current platform
    """
    if _is_stdout_utf8():
        return s
    # degrade gracefully for cp1252/others
    return (s.replace("₹", "Rs ")
             .replace(BULLET, "-")
             .replace(DASH, "-"))

def fmt_price(p: float) -> str:
    """
    Format price with appropriate currency symbol.
    
    Args:
        p: Price value
        
    Returns:
        Formatted price string
    """
    # keep ₹ if stdout is utf-8, else "Rs "
    sign = "₹" if _is_stdout_utf8() else "Rs "
    return f"{sign}{p:,.2f}"

def fmt_pct(x: float) -> str:
    """
    Format percentage with appropriate sign.
    
    Args:
        x: Percentage value
        
    Returns:
        Formatted percentage string
    """
    sign = "+" if x >= 0 else ""
    return f"{sign}{x:.1f}%"

def configure_utf8_output():
    """
    Configure stdout for UTF-8 output if possible.
    """
    try:
        # Python 3.9+ method
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        try:
            # Fallback for older Python versions
            import codecs
            sys.stdout = codecs.getwriter("utf-8")(sys.stdout.buffer)
        except Exception:
            pass

def safe_log_message(message: str) -> str:
    """
    Prepare a message for safe logging across platforms.
    
    Args:
        message: Log message with potential Unicode
        
    Returns:
        Safe message for logging
    """
    return safe_glyphs(message)

def format_stock_info(symbol: str, score: float, recommendation: str, 
                    price: float, price_change_pct: float, 
                    range_label: str, freshness_label: str) -> str:
    """
    Format stock information with safe Unicode handling.
    
    Args:
        symbol: Stock symbol
        score: Score value
        recommendation: Recommendation string
        price: Current price
        price_change_pct: Price change percentage
        range_label: Range position label
        freshness_label: Freshness label
        
    Returns:
        Formatted stock information string
    """
    price_str = fmt_price(price)
    change_str = fmt_pct(price_change_pct)
    
    # Use safe glyphs for the entire message
    message = f"{symbol}: Score = {score:.1f}, Recommendation = {recommendation}, " \
              f"Price = {price_str} ({change_str}) {BULLET} {range_label} | {freshness_label}"
    
    return safe_glyphs(message)

def format_price_display(price: float, change_pct: float = None, 
                        range_pos: str = "", freshness: str = "") -> str:
    """
    Format price display with all context information.
    
    Args:
        price: Current price
        change_pct: Price change percentage (optional)
        range_pos: Range position (optional)
        freshness: Freshness label (optional)
        
    Returns:
        Formatted price display string
    """
    price_str = fmt_price(price)
    
    if change_pct is not None:
        change_str = fmt_pct(change_pct)
        price_str += f" ({change_str})"
    
    if range_pos:
        price_str += f" {BULLET} {range_pos}"
    
    if freshness:
        price_str += f" | {freshness}"
    
    return safe_glyphs(price_str)



