import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import path from 'path';

export default defineConfig(() => {
  const token = process.env.MYRA_LOCAL_TOKEN;
  if (!token) throw new Error('Use Start_StockLens.bat to start the protected local proxy.');
  return {
    root: import.meta.dirname,
    plugins: [react(),tailwindcss()],
    resolve: {alias:{'@':path.resolve(import.meta.dirname,'.'),'buffer/':'buffer','stream':'stream-browserify','assert':'assert'}},
    define: {'process.env.GEMINI_API_KEY':JSON.stringify(''), global:'globalThis', Buffer:['buffer','Buffer']},
    build: {target:['es2022'],rollupOptions:{input:path.resolve(import.meta.dirname,'index.html')}},
    server: {host:'127.0.0.1',port:3000,strictPort:true,allowedHosts:[],cors:false,
      proxy:{'/api':{target:'http://127.0.0.1:8000',changeOrigin:false,
        configure(proxy) {
          proxy.on('proxyReq',(req)=>{
            req.setHeader('X-Myra-Local-Token',token);
            req.setHeader('X-Myra-Auth',token);
          });
        }
      }}
    }
  };
});
