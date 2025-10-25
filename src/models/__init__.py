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
        conn.info.setdefault('query_statement', []).append(statement)
    
    @event.listens_for(Engine, "after_cursor_execute")
    def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        try:
            total_time = time.time() - conn.info['query_start_time'].pop()
            sql_statement = conn.info['query_statement'].pop()
            
            # Send timing to CloudWatch via StatsD
            from utils.metrics import stats_client
            stats_client.timing('db.query.duration', total_time * 1000)
            stats_client.incr('db.query.count')
            
            # Extract query type (SELECT, INSERT, UPDATE, DELETE, CREATE)
            query_type = sql_statement.split()[0].upper() if sql_statement else 'UNKNOWN'
            
            # Log ALL queries with timing
            duration_ms = total_time * 1000
            if total_time > 0.05:
                # Slow queries as WARNING
                app.logger.warning(f"SLOW DB Query ({duration_ms:.2f}ms) [{query_type}]: {sql_statement[:150]}")
            else:
                # Normal queries as INFO
                app.logger.info(f"DB Query ({duration_ms:.2f}ms) [{query_type}]: {sql_statement[:150]}")
                
        except (IndexError, KeyError):
            pass