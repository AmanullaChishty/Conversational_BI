import streamlit as st
import psycopg2
import psycopg2.extras
from psycopg2.pool import SimpleConnectionPool
import hashlib
import json
from datetime import datetime
import uuid
import os
from dotenv import load_dotenv
import logging
from contextlib import contextmanager

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AuroraAuthSystem:
    def __init__(self):
        self.connection_pool = None
        self.init_connection_pool()
        self.init_database()
    
    def init_connection_pool(self):
        """Initialize connection pool for Aurora PostgreSQL"""
        try:
            self.connection_pool = SimpleConnectionPool(
                minconn=1,
                maxconn=20,
                host=os.getenv('AURORA_HOST'),
                port=os.getenv('AURORA_PORT', '5432'),
                database=os.getenv('AURORA_DATABASE'),
                user=os.getenv('AURORA_USERNAME'),
                password=os.getenv('AURORA_PASSWORD'),
                sslmode='require'  # Aurora requires SSL
            )
            logger.info("Connection pool initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize connection pool: {e}")
            raise
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections"""
        conn = None
        try:
            conn = self.connection_pool.getconn()
            yield conn
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            if conn:
                self.connection_pool.putconn(conn)
    
    def init_database(self):
        """Initialize the user database with required tables"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Users table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    user_id UUID UNIQUE NOT NULL DEFAULT gen_random_uuid(),
                    email VARCHAR(255) UNIQUE NOT NULL,
                    password_hash VARCHAR(64) NOT NULL,
                    first_name VARCHAR(100) NOT NULL,
                    last_name VARCHAR(100) NOT NULL,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    last_login TIMESTAMP WITH TIME ZONE,
                    is_active BOOLEAN DEFAULT TRUE
                )
            ''')
            
            # User personas table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_personas (
                    id SERIAL PRIMARY KEY,
                    user_id UUID NOT NULL,
                    job_title VARCHAR(200),
                    department VARCHAR(200),
                    company VARCHAR(200),
                    industry VARCHAR(200),
                    experience_level VARCHAR(50),
                    primary_use_case TEXT,
                    data_sources JSONB,
                    reporting_frequency VARCHAR(50),
                    technical_proficiency VARCHAR(50),
                    preferred_viz_types JSONB,
                    business_goals TEXT,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
            ''')
            
            # User sessions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_sessions (
                    id SERIAL PRIMARY KEY,
                    user_id UUID NOT NULL,
                    session_id UUID UNIQUE NOT NULL DEFAULT gen_random_uuid(),
                    queries_count INTEGER DEFAULT 0,
                    total_cost DECIMAL(10,4) DEFAULT 0.0,
                    session_start TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    session_end TIMESTAMP WITH TIME ZONE,
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
            ''')
            
            # Create indexes for better performance
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
                CREATE INDEX IF NOT EXISTS idx_users_user_id ON users(user_id);
                CREATE INDEX IF NOT EXISTS idx_personas_user_id ON user_personas(user_id);
                CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON user_sessions(user_id);
                CREATE INDEX IF NOT EXISTS idx_sessions_session_id ON user_sessions(session_id);
            ''')
            
            conn.commit()
            logger.info("Database tables initialized successfully")
    
    def hash_password(self, password):
        """Hash password using SHA-256"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def create_user(self, email, password, first_name, last_name):
        """Create a new user account"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            try:
                user_id = str(uuid.uuid4())
                password_hash = self.hash_password(password)
                
                cursor.execute('''
                    INSERT INTO users (user_id, email, password_hash, first_name, last_name)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING user_id
                ''', (user_id, email, password_hash, first_name, last_name))
                
                result = cursor.fetchone()
                conn.commit()
                logger.info(f"User created successfully: {email}")
                return True, str(result[0])
                
            except psycopg2.IntegrityError as e:
                conn.rollback()
                if "email" in str(e).lower():
                    return False, "Email already exists"
                return False, "User creation failed"
            except Exception as e:
                conn.rollback()
                logger.error(f"Error creating user: {e}")
                return False, "User creation failed"
    
    def authenticate_user(self, email, password):
        """Authenticate user login"""
        with self.get_connection() as conn:
            cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
            
            try:
                password_hash = self.hash_password(password)
                cursor.execute('''
                    SELECT user_id, first_name, last_name, is_active
                    FROM users 
                    WHERE email = %s AND password_hash = %s
                ''', (email, password_hash))
                
                result = cursor.fetchone()
                
                if result and result['is_active']:
                    # Update last login
                    cursor.execute('''
                        UPDATE users SET last_login = CURRENT_TIMESTAMP 
                        WHERE email = %s
                    ''', (email,))
                    conn.commit()
                    
                    logger.info(f"User authenticated successfully: {email}")
                    return True, {
                        'user_id': str(result['user_id']),
                        'first_name': result['first_name'],
                        'last_name': result['last_name'],
                        'email': email
                    }
                
                return False, None
                
            except Exception as e:
                logger.error(f"Authentication error: {e}")
                return False, None
    
    def save_user_persona(self, user_id, persona_data):
        """Save or update user persona information"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            try:
                # Check if persona already exists
                cursor.execute('SELECT id FROM user_personas WHERE user_id = %s', (user_id,))
                existing = cursor.fetchone()
                
                if existing:
                    # Update existing persona
                    cursor.execute('''
                        UPDATE user_personas SET
                            job_title = %s, department = %s, company = %s, industry = %s,
                            experience_level = %s, primary_use_case = %s, data_sources = %s,
                            reporting_frequency = %s, technical_proficiency = %s, 
                            preferred_viz_types = %s, business_goals = %s,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE user_id = %s
                    ''', (
                        persona_data['job_title'], persona_data['department'],
                        persona_data['company'], persona_data['industry'],
                        persona_data['experience_level'], persona_data['primary_use_case'],
                        json.dumps(persona_data['data_sources']), persona_data['reporting_frequency'],
                        persona_data['technical_proficiency'], 
                        json.dumps(persona_data['preferred_viz_types']),
                        persona_data['business_goals'], user_id
                    ))
                else:
                    # Create new persona
                    cursor.execute('''
                        INSERT INTO user_personas (
                            user_id, job_title, department, company, industry,
                            experience_level, primary_use_case, data_sources,
                            reporting_frequency, technical_proficiency, 
                            preferred_viz_types, business_goals
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ''', (
                        user_id, persona_data['job_title'], persona_data['department'],
                        persona_data['company'], persona_data['industry'],
                        persona_data['experience_level'], persona_data['primary_use_case'],
                        json.dumps(persona_data['data_sources']), persona_data['reporting_frequency'],
                        persona_data['technical_proficiency'], 
                        json.dumps(persona_data['preferred_viz_types']),
                        persona_data['business_goals']
                    ))
                
                conn.commit()
                logger.info(f"User persona saved successfully for user: {user_id}")
                return True
                
            except Exception as e:
                conn.rollback()
                logger.error(f"Error saving user persona: {e}")
                return False
    
    def get_user_persona(self, user_id):
        """Get user persona information"""
        with self.get_connection() as conn:
            cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
            
            try:
                cursor.execute('''
                    SELECT job_title, department, company, industry, experience_level,
                           primary_use_case, data_sources, reporting_frequency,
                           technical_proficiency, preferred_viz_types, business_goals
                    FROM user_personas WHERE user_id = %s
                ''', (user_id,))
                
                result = cursor.fetchone()
                
                if result:
                    return {
                        'job_title': result['job_title'],
                        'department': result['department'],
                        'company': result['company'],
                        'industry': result['industry'],
                        'experience_level': result['experience_level'],
                        'primary_use_case': result['primary_use_case'],
                        'data_sources': json.loads(result['data_sources']) if result['data_sources'] else [],
                        'reporting_frequency': result['reporting_frequency'],
                        'technical_proficiency': result['technical_proficiency'],
                        'preferred_viz_types': json.loads(result['preferred_viz_types']) if result['preferred_viz_types'] else [],
                        'business_goals': result['business_goals']
                    }
                return None
                
            except Exception as e:
                logger.error(f"Error getting user persona: {e}")
                return None
    
    def create_session(self, user_id):
        """Create a new user session"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            try:
                session_id = str(uuid.uuid4())
                cursor.execute('''
                    INSERT INTO user_sessions (user_id, session_id)
                    VALUES (%s, %s)
                    RETURNING session_id
                ''', (user_id, session_id))
                
                result = cursor.fetchone()
                conn.commit()
                logger.info(f"Session created successfully: {session_id}")
                return str(result[0])
                
            except Exception as e:
                conn.rollback()
                logger.error(f"Error creating session: {e}")
                return None
    
    def update_session_metrics(self, session_id, queries_count, total_cost):
        """Update session metrics"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            try:
                cursor.execute('''
                    UPDATE user_sessions 
                    SET queries_count = %s, total_cost = %s
                    WHERE session_id = %s
                ''', (queries_count, total_cost, session_id))
                
                conn.commit()
                logger.info(f"Session metrics updated: {session_id}")
                return True
                
            except Exception as e:
                conn.rollback()
                logger.error(f"Error updating session metrics: {e}")
                return False
    
    def close_connection_pool(self):
        """Close the connection pool"""
        if self.connection_pool:
            self.connection_pool.closeall()
            logger.info("Connection pool closed")

# Usage example
if __name__ == "__main__":
    # Initialize the auth system
    auth_system = AuroraAuthSystem()
    
    # Example usage
    try:
        # Create a user
        success, user_id = auth_system.create_user(
            "test@example.com", 
            "password123", 
            "John", 
            "Doe"
        )
        
        if success:
            print(f"User created with ID: {user_id}")
            
            # Authenticate the user
            auth_success, user_info = auth_system.authenticate_user(
                "test@example.com", 
                "password123"
            )
            
            if auth_success:
                print(f"User authenticated: {user_info}")
                
                # Save user persona
                persona_data = {
                    'job_title': 'Data Analyst',
                    'department': 'Analytics',
                    'company': 'Tech Corp',
                    'industry': 'Technology',
                    'experience_level': 'Intermediate',
                    'primary_use_case': 'Business Intelligence',
                    'data_sources': ['SQL', 'CSV', 'API'],
                    'reporting_frequency': 'Weekly',
                    'technical_proficiency': 'Intermediate',
                    'preferred_viz_types': ['Bar Chart', 'Line Chart'],
                    'business_goals': 'Improve decision making'
                }
                
                if auth_system.save_user_persona(user_info['user_id'], persona_data):
                    print("User persona saved successfully")
                
                # Create a session
                session_id = auth_system.create_session(user_info['user_id'])
                if session_id:
                    print(f"Session created: {session_id}")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        # Close connection pool
        auth_system.close_connection_pool()