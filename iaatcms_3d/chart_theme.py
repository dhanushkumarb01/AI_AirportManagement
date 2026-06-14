"""
Premium Dark Theme Configuration for IAATCMS Dashboard Charts
Modern, bright, visually striking matplotlib styling for fintech/AI monitoring dashboards
"""

import matplotlib.pyplot as plt
import matplotlib as mpl
from matplotlib import patheffects
import numpy as np

# ============================================================================
# COLOR PALETTE - Neon highlights on deep dark backgrounds
# ============================================================================

COLORS = {
    # Deep dark backgrounds
    'bg_primary': '#0D0D0D',      # Main background
    'bg_secondary': '#111111',    # Card backgrounds
    'bg_tertiary': '#1a1a1a',     # Elevated surfaces
    
    # Grid and borders
    'grid': '#2a2a2a',            # Soft grey gridlines
    'border': '#333333',          # Subtle borders
    
    # Neon accent colors (high contrast)
    'cyan': '#00E5FF',            # Bright cyan
    'lime': '#76FF03',            # Bright lime green
    'purple': '#E040FB',          # Bright purple
    'orange': '#FF9100',          # Bright orange
    'pink': '#FF4081',            # Bright pink
    'blue': '#2979FF',            # Bright blue
    'yellow': '#FFEA00',          # Bright yellow
    'red': '#FF1744',             # Bright red
    'emerald': '#00E676',         # Bright emerald
    
    # Text colors
    'text_primary': '#FFFFFF',    # Pure white
    'text_secondary': '#B0B0B0',  # Light grey
    'text_tertiary': '#808080',   # Medium grey
    
    # Status colors
    'success': '#00E676',
    'warning': '#FFEA00',
    'error': '#FF1744',
    'info': '#00E5FF',
}

# Gradient color sequences for multi-line plots
GRADIENT_COLORS = [
    COLORS['cyan'],
    COLORS['lime'],
    COLORS['purple'],
    COLORS['orange'],
    COLORS['pink'],
    COLORS['blue'],
    COLORS['yellow'],
    COLORS['emerald'],
]

# ============================================================================
# MATPLOTLIB GLOBAL CONFIGURATION
# ============================================================================

def apply_premium_theme():
    """Apply premium dark theme to all matplotlib plots globally"""
    
    # Set default figure and axes colors
    plt.rcParams['figure.facecolor'] = COLORS['bg_primary']
    plt.rcParams['axes.facecolor'] = COLORS['bg_secondary']
    
    # Grid styling
    plt.rcParams['grid.color'] = COLORS['grid']
    plt.rcParams['grid.linewidth'] = 0.5
    plt.rcParams['grid.alpha'] = 0.3
    plt.rcParams['grid.linestyle'] = '--'
    
    # Axes and spines
    plt.rcParams['axes.edgecolor'] = COLORS['border']
    plt.rcParams['axes.linewidth'] = 1.0
    plt.rcParams['axes.labelcolor'] = COLORS['text_primary']
    plt.rcParams['axes.titlecolor'] = COLORS['text_primary']
    plt.rcParams['axes.labelsize'] = 10
    plt.rcParams['axes.titlesize'] = 12
    plt.rcParams['axes.titleweight'] = 'bold'
    plt.rcParams['axes.titlepad'] = 12
    
    # Tick parameters
    plt.rcParams['xtick.color'] = COLORS['text_secondary']
    plt.rcParams['ytick.color'] = COLORS['text_secondary']
    plt.rcParams['xtick.labelsize'] = 9
    plt.rcParams['ytick.labelsize'] = 9
    plt.rcParams['xtick.major.size'] = 4
    plt.rcParams['ytick.major.size'] = 4
    plt.rcParams['xtick.major.width'] = 1
    plt.rcParams['ytick.major.width'] = 1
    
    # Lines and markers
    plt.rcParams['lines.linewidth'] = 2.5
    plt.rcParams['lines.markersize'] = 8
    plt.rcParams['lines.antialiased'] = True
    
    # Font settings
    plt.rcParams['font.family'] = 'sans-serif'
    plt.rcParams['font.sans-serif'] = ['Segoe UI', 'Arial', 'DejaVu Sans']
    plt.rcParams['font.size'] = 10
    plt.rcParams['font.weight'] = 'normal'
    
    # Legend
    plt.rcParams['legend.facecolor'] = COLORS['bg_tertiary']
    plt.rcParams['legend.edgecolor'] = COLORS['border']
    plt.rcParams['legend.framealpha'] = 0.95
    plt.rcParams['legend.fontsize'] = 9
    plt.rcParams['legend.labelcolor'] = COLORS['text_primary']
    
    # Figure
    plt.rcParams['figure.dpi'] = 100
    plt.rcParams['figure.autolayout'] = False
    plt.rcParams['savefig.facecolor'] = COLORS['bg_primary']
    plt.rcParams['savefig.edgecolor'] = 'none'
    plt.rcParams['savefig.dpi'] = 150
    
    # Disable top and right spines by default
    plt.rcParams['axes.spines.top'] = False
    plt.rcParams['axes.spines.right'] = False

# ============================================================================
# CHART STYLING FUNCTIONS
# ============================================================================

def style_axis(ax, title="", xlabel="", ylabel="", grid=True):
    """Apply premium styling to a matplotlib axis"""
    
    # Set title with glow effect
    if title:
        title_obj = ax.set_title(title, fontsize=12, fontweight='bold', 
                                 color=COLORS['text_primary'], pad=12)
        title_obj.set_path_effects([
            patheffects.withStroke(linewidth=3, foreground=COLORS['bg_primary'])
        ])
    
    # Set labels
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=10, color=COLORS['text_primary'])
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=10, color=COLORS['text_primary'])
    
    # Grid
    if grid:
        ax.grid(True, alpha=0.3, linestyle='--', linewidth=0.5, color=COLORS['grid'])
        ax.set_axisbelow(True)
    
    # Background
    ax.set_facecolor(COLORS['bg_secondary'])
    
    # Spines
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['bottom'].set_color(COLORS['border'])
    ax.spines['left'].set_color(COLORS['border'])
    
    # Tick colors
    ax.tick_params(colors=COLORS['text_secondary'], which='both')
    
    # Tight layout
    ax.margins(0.05)


def create_glow_effect(ax, line, glow_color=None, glow_width=4, glow_alpha=0.3):
    """Add glow effect to line plots"""
    if glow_color is None:
        glow_color = line.get_color()
    
    line.set_path_effects([
        patheffects.SimpleLineShadow(offset=(0, 0), shadow_color=glow_color, 
                                    alpha=glow_alpha, rho=glow_width),
        patheffects.Normal()
    ])
    return line


def plot_line_premium(ax, x, y, color=None, label=None, glow=True, marker='o', 
                     markersize=8, linewidth=2.5, alpha=1.0):
    """Create a premium styled line plot"""
    if color is None:
        color = COLORS['cyan']
    
    line = ax.plot(x, y, color=color, label=label, marker=marker, 
                   markersize=markersize, linewidth=linewidth, alpha=alpha,
                   markeredgecolor='white', markeredgewidth=1.5,
                   antialiased=True)[0]
    
    if glow:
        create_glow_effect(ax, line, glow_color=color)
    
    return line


def plot_scatter_premium(ax, x, y, color=None, label=None, size=100, 
                        alpha=0.8, edgecolor='white', edgewidth=1.5):
    """Create a premium styled scatter plot"""
    if color is None:
        color = COLORS['cyan']
    
    scatter = ax.scatter(x, y, c=color, s=size, alpha=alpha, 
                        edgecolors=edgecolor, linewidths=edgewidth,
                        label=label, antialiased=True)
    
    # Add subtle glow to scatter points
    for i, (xi, yi) in enumerate(zip(x, y)):
        circle = plt.Circle((xi, yi), radius=0.01, color=color, 
                          alpha=0.2, transform=ax.transData)
        ax.add_patch(circle)
    
    return scatter


def plot_bar_premium(ax, x, y, color=None, label=None, alpha=0.9, 
                    edgecolor='white', edgewidth=1.0, width=0.8):
    """Create a premium styled bar chart"""
    if color is None:
        color = COLORS['cyan']
    
    # Handle both numeric and string x values
    if isinstance(x[0], str):
        x_pos = np.arange(len(x))
        bars = ax.bar(x_pos, y, color=color, alpha=alpha, 
                     edgecolor=edgecolor, linewidth=edgewidth,
                     width=width, label=label)
        ax.set_xticks(x_pos)
        ax.set_xticklabels(x, rotation=45, ha='right')
    else:
        bars = ax.bar(x, y, color=color, alpha=alpha, 
                     edgecolor=edgecolor, linewidth=edgewidth,
                     width=width, label=label)
    
    # Add subtle gradient effect to bars
    for bar in bars:
        bar.set_path_effects([
            patheffects.withSimplePatchShadow(offset=(0, -2), 
                                             shadow_rgbFace=color, alpha=0.3)
        ])
    
    return bars


def plot_multiline_premium(ax, x_data, y_data_list, labels=None, colors=None):
    """Create multiple premium styled lines with gradient colors"""
    if colors is None:
        colors = GRADIENT_COLORS[:len(y_data_list)]
    
    if labels is None:
        labels = [f"Series {i+1}" for i in range(len(y_data_list))]
    
    lines = []
    for i, (y_data, color, label) in enumerate(zip(y_data_list, colors, labels)):
        line = plot_line_premium(ax, x_data, y_data, color=color, 
                                label=label, glow=True)
        lines.append(line)
    
    return lines


def add_value_labels(ax, bars, format_string='{:.1f}', fontsize=9, 
                    color=None, offset=3):
    """Add value labels on top of bars"""
    if color is None:
        color = COLORS['text_primary']
    
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height + offset,
               format_string.format(height),
               ha='center', va='bottom', fontsize=fontsize, 
               color=color, fontweight='bold')


def create_gradient_colormap(color1, color2, n=256):
    """Create a gradient colormap between two colors"""
    from matplotlib.colors import LinearSegmentedColormap
    
    cdict = {
        'red':   [(0, *hex_to_rgb(color1)[:1], *hex_to_rgb(color1)[:1]), 
                  (1, *hex_to_rgb(color2)[:1], *hex_to_rgb(color2)[:1])],
        'green': [(0, *hex_to_rgb(color1)[1:2], *hex_to_rgb(color1)[1:2]), 
                  (1, *hex_to_rgb(color2)[1:2], *hex_to_rgb(color2)[1:2])],
        'blue':  [(0, *hex_to_rgb(color1)[2:3], *hex_to_rgb(color1)[2:3]), 
                  (1, *hex_to_rgb(color2)[2:3], *hex_to_rgb(color2)[2:3])]
    }
    
    return LinearSegmentedColormap('custom_gradient', cdict, n)


def hex_to_rgb(hex_color):
    """Convert hex color to RGB tuple (0-1 range)"""
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16)/255.0 for i in (0, 2, 4))


def create_empty_plot(ax, message="No data available"):
    """Create a styled empty plot with message"""
    ax.text(0.5, 0.5, message, 
           ha='center', va='center',
           fontsize=14, color=COLORS['text_tertiary'],
           transform=ax.transAxes,
           fontstyle='italic')
    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['bottom'].set_visible(False)
    ax.spines['left'].set_visible(False)


# ============================================================================
# INITIALIZATION
# ============================================================================

# Apply theme on import
apply_premium_theme()
