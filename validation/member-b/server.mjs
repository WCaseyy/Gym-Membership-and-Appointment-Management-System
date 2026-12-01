import { PGlite } from '@electric-sql/pglite';
import { btree_gist } from '@electric-sql/pglite/contrib/btree_gist';
import { PGLiteSocketServer } from '@electric-sql/pglite-socket';
const db = await PGlite.create({extensions:{btree_gist}});
const server = new PGLiteSocketServer({db, host:'127.0.0.1', port:55439, maxConnections:1});
await server.start();
console.log(await db.query('select version()'));
process.on('SIGINT',async()=>{await server.stop();await db.close();process.exit(0)});
