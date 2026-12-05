import {defineConfig,loadEnv} from 'vite';import react from '@vitejs/plugin-react';
export default defineConfig(({command,mode})=>{
 const env=loadEnv(mode,'.','');
 if(command==='build'&&env.VITE_MOCK==='1')throw new Error('Mock mode is for development only; use the default production build.');
 return{plugins:[react()],server:{host:'127.0.0.1',port:5173,strictPort:true,proxy:{'/api/v1':{target:'http://127.0.0.1:8000',ws:true}}}};
});
