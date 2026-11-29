/** Dark healthcare theme tokens (spec §9, adapted for dark UI), refreshed with a vivid aurora palette */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: { extend: {
    colors: { bg:'#050b17', s1:'#0d1730', s2:'#16244a', line:'#26396a', ink:'#eaf3ff', mute:'#9db2d6',
      brand:{ DEFAULT:'#2ee6cf', deep:'#0f766e' }, violet2:'#a78bfa', rose2:'#f472b6', urgent:'#ff6b8b', priority:'#ffc247', routine:'#5eb4ff', ok:'#4ade80' },
    fontFamily: {
      sans:['Figtree','Noto Sans Tamil','Noto Sans Devanagari','system-ui','sans-serif'],
      display:['Bricolage Grotesque','Noto Sans Tamil','Noto Sans Devanagari','Figtree','system-ui','sans-serif'] },
  } },
  plugins: [],
};
