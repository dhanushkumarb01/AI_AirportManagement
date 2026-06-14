# 📊 Premium Dark Chart Theme - IAATCMS Dashboard

## Overview
The IAATCMS project now features a **premium dark theme** for all matplotlib visualizations, designed to match modern fintech and AI monitoring dashboards. The theme provides eye-catching, high-contrast charts that look professional and are easy to read on dark UIs.

## ✨ Key Features

### 🎨 Visual Design
- **Deep dark backgrounds** (#0D0D0D, #111111) for modern aesthetic
- **Neon accent colors** (cyan, lime, purple, orange) for high visibility
- **Soft grey gridlines** (#2a2a2a) with 30% opacity
- **Anti-aliased lines** for smooth rendering
- **Glow effects** on lines and markers for depth
- **Gradient color sequences** for multi-series plots
- **Professional typography** (Segoe UI, optimized sizes)

### 🎯 Chart Types Styled
1. **Scatter Plots** - Priority scores with gradient colors
2. **Line Charts** - Fuel levels and weather severity with glow
3. **Bar Charts** - Runway usage with subtle shadows
4. **Multi-line Plots** - Ready for time-series data
5. **Empty State** - Elegant "No data" messages

## 🎨 Color Palette

### Core Colors
```python
'bg_primary': '#0D0D0D'      # Main background
'bg_secondary': '#111111'    # Card backgrounds  
'bg_tertiary': '#1a1a1a'     # Elevated surfaces
'grid': '#2a2a2a'            # Gridlines
'border': '#333333'          # Borders
```

### Neon Accents
```python
'cyan': '#00E5FF'            # Bright cyan
'lime': '#76FF03'            # Bright lime green
'purple': '#E040FB'          # Bright purple
'orange': '#FF9100'          # Bright orange
'pink': '#FF4081'            # Bright pink
'blue': '#2979FF'            # Bright blue
'yellow': '#FFEA00'          # Bright yellow
'red': '#FF1744'             # Bright red
'emerald': '#00E676'         # Bright emerald
```

### Text Colors
```python
'text_primary': '#FFFFFF'    # Pure white
'text_secondary': '#B0B0B0'  # Light grey
'text_tertiary': '#808080'   # Medium grey
```

## 🔧 Usage

### Automatic Application
The theme is **automatically applied** to all matplotlib plots when you import the module:

```python
import chart_theme  # Theme applies globally
from chart_theme import COLORS, plot_line_premium, plot_scatter_premium
```

### Available Functions

#### 1. Style Axis
```python
from chart_theme import style_axis

style_axis(ax, title="My Chart", xlabel="X Axis", ylabel="Y Axis", grid=True)
```

#### 2. Premium Line Plot
```python
from chart_theme import plot_line_premium

plot_line_premium(ax, x_data, y_data, 
                 color=COLORS['cyan'],
                 label='Series 1',
                 glow=True,
                 marker='o',
                 markersize=8)
```

#### 3. Premium Scatter Plot
```python
from chart_theme import plot_scatter_premium

plot_scatter_premium(ax, x_data, y_data,
                    color=COLORS['lime'],
                    size=120,
                    alpha=0.85,
                    edgecolor='white')
```

#### 4. Premium Bar Chart
```python
from chart_theme import plot_bar_premium

plot_bar_premium(ax, categories, values,
                color=COLORS['orange'],
                alpha=0.9,
                edgecolor='white')
```

#### 5. Empty State
```python
from chart_theme import create_empty_plot

create_empty_plot(ax, message="No data available")
```

## 📊 Current Dashboard Implementation

### Flight Priority Scores
- **Type**: Scatter plot
- **Color**: Cyan (#00E5FF)
- **Features**: Large markers (120px), white edges, glow effect
- **Purpose**: Shows priority distribution across active flights

### Fuel Levels
- **Type**: Line chart
- **Color**: Lime (#76FF03)
- **Features**: Circular markers, glow effect, critical threshold line at 20%
- **Purpose**: Monitors fuel status with warning indicator

### Weather Severity
- **Type**: Line chart
- **Color**: Purple (#E040FB)
- **Features**: Square markers, glow effect
- **Purpose**: Tracks weather conditions affecting operations

### Runway Assignment
- **Type**: Bar chart
- **Color**: Orange (#FF9100)
- **Features**: Subtle shadows, rotated labels
- **Purpose**: Displays runway/gate usage distribution

## 🎨 Styling Details

### Grid & Background
- Background: #111111 (dark grey)
- Grid: #2a2a2a with 30% alpha
- Grid style: Dashed lines (--) at 0.5pt width

### Typography
- **Titles**: 12pt bold, white (#FFFFFF)
- **Axis Labels**: 10pt regular, white
- **Tick Labels**: 9pt regular, light grey (#B0B0B0)
- **Font Family**: Segoe UI → Arial → DejaVu Sans

### Lines & Markers
- **Line Width**: 2.5pt (premium thickness)
- **Marker Size**: 8pt default
- **Marker Edge**: White, 1.5pt width
- **Anti-aliasing**: Always enabled

### Glow Effects
- **Implementation**: Path effects with shadow
- **Width**: 4pt glow radius
- **Alpha**: 30% transparency
- **Color**: Matches line color

## 🔄 Extending the Theme

### Adding Custom Charts

```python
from chart_theme import COLORS, style_axis, GRADIENT_COLORS
import matplotlib.pyplot as plt

# Create figure
fig, ax = plt.subplots(facecolor=COLORS['bg_primary'])

# Your plotting code
ax.plot(x, y, color=COLORS['cyan'], linewidth=2.5)

# Apply styling
style_axis(ax, title="Custom Chart", grid=True)

plt.tight_layout()
plt.show()
```

### Using Gradient Colors for Multiple Series

```python
from chart_theme import GRADIENT_COLORS, plot_multiline_premium

# Multiple y-axis data
y_data_list = [series1, series2, series3]
labels = ['Flight A', 'Flight B', 'Flight C']

# Plot with automatic gradient coloring
plot_multiline_premium(ax, x_data, y_data_list, 
                      labels=labels,
                      colors=GRADIENT_COLORS[:3])
```

### Creating Custom Color Gradients

```python
from chart_theme import create_gradient_colormap

# Create gradient from cyan to purple
cmap = create_gradient_colormap('#00E5FF', '#E040FB', n=256)

# Use in plot
scatter = ax.scatter(x, y, c=values, cmap=cmap)
```

## 🎯 Best Practices

### DO ✅
- Use the provided `plot_*_premium()` functions for consistent styling
- Apply `style_axis()` to all axes for uniform appearance
- Use COLORS dictionary for consistent color scheme
- Enable glow effects on important data lines
- Use `create_empty_plot()` for no-data states

### DON'T ❌
- Don't use default matplotlib colors (grey, blue, etc.)
- Don't disable anti-aliasing
- Don't use small font sizes (<8pt)
- Don't overcrowd charts with too many series
- Don't use light backgrounds

## 🚀 Performance Tips

1. **Glow Effects**: Can be disabled for better performance on large datasets
   ```python
   plot_line_premium(ax, x, y, glow=False)
   ```

2. **Marker Sizes**: Reduce for many data points
   ```python
   plot_scatter_premium(ax, x, y, size=50)  # Instead of 120
   ```

3. **Anti-aliasing**: Keep enabled for professional look, minimal performance impact

## 📈 Future Enhancements

### Planned Features
- [ ] Animated transitions between data updates
- [ ] Interactive hover tooltips (using mpld3 or plotly)
- [ ] Real-time streaming data support
- [ ] 3D plot styling
- [ ] Heatmap templates
- [ ] Network graph styling
- [ ] Gantt chart templates for scheduling

### Potential Integrations
- **Plotly**: For interactive web-based dashboards
- **Bokeh**: For real-time streaming visualizations
- **Seaborn**: Enhanced statistical plots
- **Altair**: Declarative visualization

## 🐛 Troubleshooting

### Charts Look Washed Out
- **Cause**: Theme not applied
- **Fix**: Ensure `import chart_theme` is at top of file

### Colors Not Matching
- **Cause**: Using matplotlib defaults instead of COLORS dict
- **Fix**: Always use `COLORS['cyan']` instead of `'cyan'`

### Glow Effect Not Visible
- **Cause**: Background color conflict
- **Fix**: Ensure `ax.set_facecolor(COLORS['bg_secondary'])`

### Fonts Look Different
- **Cause**: Segoe UI not available on system
- **Fix**: Install Segoe UI or edit font family in `chart_theme.py`

## 📝 Technical Details

### Dependencies
- `matplotlib >= 3.0`
- `numpy` (for gradient calculations)
- No additional dependencies required

### File Structure
```
iaatcms_3d/
├── chart_theme.py         # Main theme module
├── main.py                # Updated with theme integration
└── CHART_THEME_GUIDE.md   # This file
```

### Global Configuration
The theme modifies these matplotlib rcParams:
- `figure.facecolor`
- `axes.facecolor`
- `grid.color`, `grid.linewidth`, `grid.alpha`
- `axes.edgecolor`, `axes.labelcolor`
- `lines.linewidth`, `lines.antialiased`
- `font.family`, `font.size`
- `legend.facecolor`, `legend.edgecolor`

## 🎓 Examples

### Example 1: Time Series Chart
```python
import matplotlib.pyplot as plt
from chart_theme import COLORS, style_axis, plot_line_premium

fig, ax = plt.subplots(figsize=(12, 6), facecolor=COLORS['bg_primary'])

# Plot data
plot_line_premium(ax, timestamps, delays, 
                 color=COLORS['orange'],
                 label='Delays',
                 glow=True)

style_axis(ax, title="✈️ Flight Delays Over Time",
          xlabel="Time", ylabel="Minutes", grid=True)

ax.legend()
plt.tight_layout()
plt.show()
```

### Example 2: Multi-Category Bar Chart
```python
from chart_theme import COLORS, style_axis, plot_bar_premium

fig, ax = plt.subplots(facecolor=COLORS['bg_primary'])

categories = ['RWY 09', 'RWY 27', 'GATE 1', 'GATE 2']
values = [15, 12, 8, 10]

plot_bar_premium(ax, categories, values, color=COLORS['blue'])
style_axis(ax, title="🛬 Runway Usage", ylabel="Count")

plt.xticks(rotation=45)
plt.tight_layout()
plt.show()
```

### Example 3: Priority Distribution
```python
from chart_theme import COLORS, style_axis, plot_scatter_premium

fig, ax = plt.subplots(facecolor=COLORS['bg_primary'])

plot_scatter_premium(ax, flight_ids, priorities,
                    color=COLORS['cyan'],
                    size=150,
                    alpha=0.8)

style_axis(ax, title="🎯 Flight Priority Scores",
          xlabel="Flight ID", ylabel="Priority (0-1)")

plt.tight_layout()
plt.show()
```

---

## 🎉 Result
Your IAATCMS dashboard now features **professional, eye-catching charts** that match modern fintech/AI monitoring standards with:
- ✨ Striking neon colors on deep dark backgrounds
- 🎨 Smooth anti-aliased rendering
- 💫 Subtle glow effects for depth
- 📊 Consistent, readable typography
- 🔧 Easy-to-use styling functions
- 🚀 Automatic theme application

The charts are **production-ready** and will impress stakeholders with their modern, premium appearance!
