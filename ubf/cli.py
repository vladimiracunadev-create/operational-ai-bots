"""CLI y servicio local. Ejecutar desde la raíz: python -m ubf ..."""
import argparse
import json
import os
import sys
import time
from .runtime import Runtime, dump

def main(argv=None):
    p=argparse.ArgumentParser(prog='ubf'); p.add_argument('--root',default='.ubf'); p.add_argument('--config',default='config/bots.json')
    sub=p.add_subparsers(dest='cmd',required=True)
    for name in ('init','status','tick','demo'): sub.add_parser(name)
    e=sub.add_parser('emit'); e.add_argument('event'); e.add_argument('--payload',default='{}'); e.add_argument('--id'); e.add_argument('--correlation')
    m=sub.add_parser('run'); m.add_argument('bot'); m.add_argument('--payload',default='{}')
    for name in ('enable','disable'):
        c=sub.add_parser(name); c.add_argument('bot')
    c=sub.add_parser('cancel'); c.add_argument('run_id')
    q=sub.add_parser('dlq').add_subparsers(dest='dlq_cmd',required=True)
    q.add_parser('list')
    for name in ('retry','discard'): q.add_parser(name).add_argument('run_id')
    t=sub.add_parser('trace'); t.add_argument('correlation_id')
    w=sub.add_parser('work'); w.add_argument('--limit',type=int,default=100)
    d=sub.add_parser('daemon'); d.add_argument('--poll',type=float,default=2)
    s=sub.add_parser('serve'); s.add_argument('--port',type=int,default=8765); s.add_argument('--poll',type=float,default=2)
    z=sub.add_parser('simular'); z.add_argument('bot',nargs='?'); z.add_argument('--consola',action='store_true'); z.add_argument('--port',type=int,default=8770)
    args=p.parse_args(argv); rt=None
    try:
        if args.cmd=='simular':
            # No usa --root ni --config: cada escenario corre en una carpeta temporal propia.
            from . import simulador
            if args.consola or args.bot: simulador.consola(args.bot)
            else: simulador.servir(args.port)
            return 0
        rt=Runtime(args.root,args.config); cmd=args.cmd
        if cmd=='init': result={'root':str(rt.root),'bots':list(rt.bots)}
        elif cmd=='status': result=rt.status()
        elif cmd=='tick': result=rt.tick()
        elif cmd=='emit': result={'event_id':rt.emit(args.event,json.loads(args.payload),event_id=args.id,correlation_id=args.correlation)}
        elif cmd=='run': result={'event_id':rt.manual(args.bot,json.loads(args.payload))}
        elif cmd in ('enable','disable'): rt.control(args.bot,cmd=='enable'); result={'bot':args.bot,'enabled':rt.enabled(rt.bots[args.bot])}
        elif cmd=='cancel': result={'run_id':args.run_id,'status':rt.cancel(args.run_id)}
        elif cmd=='dlq':
            if args.dlq_cmd=='list': result=rt.dead_letters()
            elif args.dlq_cmd=='retry': rt.requeue(args.run_id); result={'requeued':args.run_id}
            else: rt.discard(args.run_id); result={'discarded':args.run_id}
        elif cmd=='trace': result=rt.trace(args.correlation_id)
        elif cmd=='work': result={'executed':rt.work(args.limit)}
        elif cmd=='demo':
            eid=rt.emit('order.created',{'order_id':'DEMO-001','status':'confirmed','amount':12000},source='demo')
            rt.work(); result={'correlation_id':eid,**rt.trace(eid)}
        elif cmd=='daemon':
            if not 0.1<=args.poll<=3600: raise ValueError('poll fuera de rango')
            print('Runtime activo; Ctrl+C para detener',flush=True)
            while True:
                stats=rt.tick()
                if any(stats.values()): print(dump(stats),flush=True)
                time.sleep(args.poll)
        elif cmd=='serve':
            from .server import serve
            if not 0.1<=args.poll<=3600: raise ValueError('poll fuera de rango')
            serve(rt,args.port,args.poll,os.environ.get('UBF_WEBHOOK_TOKEN','')); return 0
        print(json.dumps(result,ensure_ascii=False,indent=2)); return 0
    except KeyboardInterrupt: return 0
    except (ValueError,KeyError,TypeError,OSError) as exc:
        print(f'Error: {exc}',file=sys.stderr); return 2
    finally:
        if rt: rt.close()
