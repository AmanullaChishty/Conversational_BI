import streamlit as st
import json
from datetime import datetime
import uuid
import os
from dotenv import load_dotenv
from supabase import create_client, Client
import hashlib

# Load environment variables
load_dotenv()

class AuthSystem:
    def __init__(self):
        # Initialize Supabase client
        supabase_url = os.getenv("SUPABASE_URL")
        supabase_key = os.getenv("SUPABASE_ANON_KEY")
        
        if not supabase_url or not supabase_key:
            raise ValueError("Supabase URL and ANON KEY must be set in environment variables")
        
        self.supabase: Client = create_client(supabase_url, supabase_key)
    
    def hash_password(self, password):
        """Hash password using SHA-256"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def create_user(self, email, password, first_name, last_name):
        """Create a new user account"""
        try:
            user_id = str(uuid.uuid4())
            password_hash = self.hash_password(password)
            
            # Insert user into Supabase
            response = self.supabase.table('users').insert({
                'user_id': user_id,
                'email': email,
                'password_hash': password_hash,
                'first_name': first_name,
                'last_name': last_name,
                'is_active': True
            }).execute()
            
            if response.data:
                return True, user_id
            else:
                return False, "Failed to create user"
                
        except Exception as e:
            if "duplicate key" in str(e).lower() or "unique constraint" in str(e).lower():
                return False, "Email already exists"
            return False, f"Error creating user: {str(e)}"
    
    def authenticate_user(self, email, password):
        """Authenticate user login"""
        try:
            password_hash = self.hash_password(password)
            
            # Query user from Supabase
            response = self.supabase.table('users').select(
                'user_id, first_name, last_name, is_active'
            ).eq('email', email).eq('password_hash', password_hash).execute()
            
            if response.data and len(response.data) > 0:
                user = response.data[0]
                
                if user['is_active']:
                    # Update last login
                    self.supabase.table('users').update({
                        'last_login': datetime.now().isoformat()
                    }).eq('email', email).execute()
                    
                    return True, {
                        'user_id': user['user_id'],
                        'first_name': user['first_name'],
                        'last_name': user['last_name'],
                        'email': email
                    }
            
            return False, None
            
        except Exception as e:
            print(f"Authentication error: {str(e)}")
            return False, None
    
    def save_user_persona(self, user_id, persona_data):
        """Save or update user persona information"""
        try:
            # Check if persona already exists
            response = self.supabase.table('user_personas').select('id').eq('user_id', user_id).execute()
            
            persona_payload = {
                'user_id': user_id,
                'job_title': persona_data['job_title'],
                'department': persona_data['department'],
                # 'company': persona_data['company'],
                # 'industry': persona_data['industry'],
                # 'experience_level': persona_data['experience_level'],
                # 'primary_use_case': persona_data['primary_use_case'],
                # 'data_sources': json.dumps(persona_data['data_sources']),
                # 'reporting_frequency': persona_data['reporting_frequency'],
                # 'technical_proficiency': persona_data['technical_proficiency'],
                # 'preferred_viz_types': json.dumps(persona_data['preferred_viz_types']),
                # 'business_goals': persona_data['business_goals']
            }
            
            if response.data and len(response.data) > 0:
                # Update existing persona
                persona_payload['updated_at'] = datetime.now().isoformat()
                self.supabase.table('user_personas').update(persona_payload).eq('user_id', user_id).execute()
            else:
                # Create new persona
                self.supabase.table('user_personas').insert(persona_payload).execute()
            
            return True
            
        except Exception as e:
            print(f"Error saving persona: {str(e)}")
            return False
    
    def get_user_persona(self, user_id):
        """Get user persona information"""
        try:
            response = self.supabase.table('user_personas').select(
                'job_title, department'
                # ',company, industry, experience_level, primary_use_case, data_sources, reporting_frequency, '
                # 'technical_proficiency, preferred_viz_types, business_goals'
            ).eq('user_id', user_id).execute()
            
            if response.data and len(response.data) > 0:
                result = response.data[0]
                return {
                    'job_title': result['job_title'],
                    'department': result['department'],
                    # 'company': result['company'],
                    # 'industry': result['industry'],
                    # 'experience_level': result['experience_level'],
                    # 'primary_use_case': result['primary_use_case'],
                    # 'data_sources': json.loads(result['data_sources']) if result['data_sources'] else [],
                    # 'reporting_frequency': result['reporting_frequency'],
                    # 'technical_proficiency': result['technical_proficiency'],
                    # 'preferred_viz_types': json.loads(result['preferred_viz_types']) if result['preferred_viz_types'] else [],
                    # 'business_goals': result['business_goals']
                }
            return None
            
        except Exception as e:
            print(f"Error getting persona: {str(e)}")
            return None
    
    def create_session(self, user_id):
        """Create a new user session"""
        try:
            session_id = str(uuid.uuid4())
            
            response = self.supabase.table('user_sessions').insert({
                'user_id': user_id,
                'session_id': session_id,
                'queries_count': 0,
                'total_cost': 0.0
            }).execute()
            
            if response.data:
                return session_id
            return None
            
        except Exception as e:
            print(f"Error creating session: {str(e)}")
            return None
    
    def update_session_metrics(self, session_id, queries_count, total_cost):
        """Update session metrics"""
        try:
            self.supabase.table('user_sessions').update({
                'queries_count': queries_count,
                'total_cost': total_cost
            }).eq('session_id', session_id).execute()
            
            return True
            
        except Exception as e:
            print(f"Error updating session metrics: {str(e)}")
            return False
    
    def end_session(self, session_id):
        """End a user session"""
        try:
            self.supabase.table('user_sessions').update({
                'session_end': datetime.now().isoformat()
            }).eq('session_id', session_id).execute()
            
            return True
            
        except Exception as e:
            print(f"Error ending session: {str(e)}")
            return False