-- Generated from SQLAlchemy models (MySQL). App also auto-creates tables and seeds sample data on first start.
CREATE DATABASE IF NOT EXISTS smartlibrary;
USE smartlibrary;

CREATE TABLE author (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(120) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE category (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(120) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE log (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	text VARCHAR(250), 
	created DATETIME, 
	PRIMARY KEY (id)
);

CREATE TABLE note (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	text VARCHAR(250), 
	created DATETIME, 
	PRIMARY KEY (id)
);

CREATE TABLE plan (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(80) NOT NULL, 
	duration_days INTEGER NOT NULL, 
	max_books INTEGER NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE publisher (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(120) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE setting (
	`key` VARCHAR(40) NOT NULL, 
	value VARCHAR(200), 
	PRIMARY KEY (`key`)
);

CREATE TABLE user (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(100) NOT NULL, 
	email VARCHAR(120) NOT NULL, 
	pw VARCHAR(255) NOT NULL, 
	`role` VARCHAR(20) NOT NULL, 
	active BOOL, 
	PRIMARY KEY (id), 
	UNIQUE (email)
);

CREATE TABLE book (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	isbn VARCHAR(20) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	author_id INTEGER NOT NULL, 
	publisher_id INTEGER NOT NULL, 
	category_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	available INTEGER NOT NULL, 
	cover VARCHAR(200), 
	rating FLOAT DEFAULT 0, 
	PRIMARY KEY (id), 
	UNIQUE (isbn), 
	FOREIGN KEY(author_id) REFERENCES author (id), 
	FOREIGN KEY(publisher_id) REFERENCES publisher (id), 
	FOREIGN KEY(category_id) REFERENCES category (id)
);

CREATE TABLE `member` (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	phone VARCHAR(20), 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES user (id)
);

CREATE TABLE issue (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	book_id INTEGER NOT NULL, 
	member_id INTEGER NOT NULL, 
	issued DATE NOT NULL, 
	due DATE NOT NULL, 
	returned DATE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(book_id) REFERENCES book (id), 
	FOREIGN KEY(member_id) REFERENCES `member` (id)
);

CREATE TABLE req (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	book_id INTEGER NOT NULL, 
	member_id INTEGER NOT NULL, 
	kind VARCHAR(10) NOT NULL, 
	status VARCHAR(12) NOT NULL, 
	created DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(book_id) REFERENCES book (id), 
	FOREIGN KEY(member_id) REFERENCES `member` (id)
);

CREATE TABLE subscription (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	member_id INTEGER NOT NULL, 
	plan_id INTEGER NOT NULL, 
	start DATE NOT NULL, 
	end DATE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(member_id) REFERENCES `member` (id), 
	FOREIGN KEY(plan_id) REFERENCES plan (id)
);

CREATE TABLE penalty (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	issue_id INTEGER NOT NULL, 
	member_id INTEGER NOT NULL, 
	amount FLOAT NOT NULL, 
	paid BOOL, 
	paid_on DATE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(issue_id) REFERENCES issue (id), 
	FOREIGN KEY(member_id) REFERENCES `member` (id)
);

