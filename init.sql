create table if not exists users(id serial primary key,username text unique,password_hash text,role text);
create table if not exists bookings(id serial primary key,user_id int references users(id),idempotency_key text unique,flight_id text,hotel_id text,amount numeric,status text,created timestamptz default now());
create table if not exists payments(id serial primary key,booking_id int references bookings(id),amount numeric,status text,ts timestamptz default now());
create table if not exists dependency_calls(id serial primary key,ts timestamptz default now(),dependency text,outcome text,latency_ms numeric,breaker_state text);
create table if not exists breaker_events(id serial primary key,ts timestamptz default now(),dependency text,from_state text,to_state text,reason text);
create table if not exists audit_log(id serial primary key,ts timestamptz default now(),"user" text,action text,detail text);
