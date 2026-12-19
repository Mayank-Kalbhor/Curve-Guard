import tailwind from '@tailwindcss/vite'
export default {plugins:[tailwind()],server:{proxy:{'/api':process.env.CURVE_API||'http://127.0.0.1:8000'}}}
