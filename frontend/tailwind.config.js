/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Design System V2 Palette
        ink: '#071B2B',
        canvas: '#EEEEEE',
        teal: '#167D8D',
        mist: '#B9E4E8',
        coral: '#FF6082',
        amber: '#FF9A00',
        mint: '#4ADD82',
        surface: '#FFFFFF',

        // Semantic & compatibility CSS variable mappings
        background: 'hsl(var(--background))',
        foreground: 'hsl(var(--foreground))',
        card: {
          DEFAULT: 'hsl(var(--card))',
          foreground: 'hsl(var(--card-foreground))',
        },
        popover: {
          DEFAULT: 'hsl(var(--popover))',
          foreground: 'hsl(var(--popover-foreground))',
        },
        primary: {
          DEFAULT: 'hsl(var(--primary))',
          foreground: 'hsl(var(--primary-foreground))',
        },
        secondary: {
          DEFAULT: 'hsl(var(--secondary))',
          foreground: 'hsl(var(--secondary-foreground))',
        },
        muted: {
          DEFAULT: 'hsl(var(--muted))',
          foreground: 'hsl(var(--muted-foreground))',
        },
        accent: {
          DEFAULT: 'hsl(var(--accent))',
          foreground: 'hsl(var(--accent-foreground))',
        },
        destructive: {
          DEFAULT: 'hsl(var(--destructive))',
          foreground: 'hsl(var(--destructive-foreground))',
        },
        border: 'hsl(var(--border))',
        input: 'hsl(var(--input))',
        ring: 'hsl(var(--ring))',
      },
      borderRadius: {
        card: '20px',
        pill: '999px',
        field: '12px',
        lg: 'var(--radius)',
        md: 'calc(var(--radius) - 2px)',
        sm: 'calc(var(--radius) - 4px)',
      },
      boxShadow: {
        card: '3px 3px 0px #071B2B',
        frame: '3px 3px 0px #071B2B',
        'frame-sm': '2px 2px 0px #071B2B',
        'frame-md': '3px 3px 0px #071B2B',
        'frame-lg': '5px 5px 0px #071B2B',
        'frame-xl': '6px 6px 0px #071B2B',
        'frame-hover': '4px 4px 0px #071B2B',
      },
      borderWidth: {
        DEFAULT: '1px',
        '0': '0',
        '2': '2px',
        '2.5': '2.5px',
        '3': '3px',
        '3.5': '3.5px',
        '4': '4px',
        '5': '5px',
        'frame-sm': '2.5px',
        frame: '3px',
        'frame-lg': '4px',
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', '-apple-system', 'Segoe UI', 'Roboto', 'Arial', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
}
