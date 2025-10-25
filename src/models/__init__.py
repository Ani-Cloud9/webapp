from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from sqlalchemy import event
from sqlalchemy.engine import Engine
import time

db = SQLAlchemy()
bcrypt = Bcrypt()

def init_app(app):
    db.init_app(app)
    bcrypt.init_app(app)
    
    # Automatic database query timing for ALL queries
    @event.listens_for(Engine, "before_cursor_execute")
    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        conn.info.setdefault('query_start_time', []).append(time.time())
    
    @event.listens_for(Engine, "after_cursor_execute")
    def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        try:
            total_time = time.time() - conn.info['query_start_time'].pop()
            
            # Send timing to CloudWatch via StatsD
            from utils.metrics import stats_client
            stats_client.timing('db.query.duration', total_time * 1000)
            stats_client.incr('db.query.count')
            
            # Log slow queries (>50ms)
            if total_time > 0.05:
                app.logger.warning(f"Slow query ({total_time*1000:.2f}ms): {statement[:200]}")
                
        except (IndexError, KeyError):
            pass