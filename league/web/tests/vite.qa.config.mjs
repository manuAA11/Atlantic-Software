// Local UI acceptance only. Production builds never import this fixture transport.
import {fileURLToPath} from 'node:url';
export default {
 resolve:{alias:[{find:'./api',replacement:fileURLToPath(new URL('./ui-api.ts',import.meta.url))}]},
 server:{host:'127.0.0.1',port:5174,strictPort:true},
};
