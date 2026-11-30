CREATE DATABASE IF NOT EXISTS pune_metro;
USE pune_metro;

CREATE TABLE stations (
  station_id INT PRIMARY KEY AUTO_INCREMENT,
  station_code VARCHAR(32) UNIQUE NOT NULL,
  station_name VARCHAR(80) NOT NULL,
  line_name VARCHAR(50) NOT NULL,
  zone_name VARCHAR(40) NOT NULL
);

CREATE TABLE bookings (
  booking_id BIGINT PRIMARY KEY AUTO_INCREMENT,
  booking_code VARCHAR(16) UNIQUE NOT NULL,
  user_id BIGINT NOT NULL,
  source_station_id INT NOT NULL,
  destination_station_id INT NOT NULL,
  passenger_count INT NOT NULL,
  ticket_type ENUM('one-way', 'return') NOT NULL,
  total_fare DECIMAL(10,2) NOT NULL,
  travel_date DATE NOT NULL,
  status ENUM('CONFIRMED', 'CANCELLED') DEFAULT 'CONFIRMED',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (source_station_id) REFERENCES stations(station_id),
  FOREIGN KEY (destination_station_id) REFERENCES stations(station_id)
);

DELIMITER //
CREATE PROCEDURE create_booking(
  IN p_code VARCHAR(16), IN p_user_id BIGINT, IN p_source INT, IN p_destination INT,
  IN p_passengers INT, IN p_type VARCHAR(20), IN p_fare DECIMAL(10,2), IN p_date DATE
)
BEGIN
  START TRANSACTION;
  INSERT INTO bookings (booking_code, user_id, source_station_id, destination_station_id,
    passenger_count, ticket_type, total_fare, travel_date)
  VALUES (p_code, p_user_id, p_source, p_destination, p_passengers, p_type, p_fare, p_date);
  COMMIT;
END //

CREATE TRIGGER validate_booking BEFORE INSERT ON bookings
FOR EACH ROW
BEGIN
  IF NEW.source_station_id = NEW.destination_station_id OR NEW.passenger_count < 1 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Invalid booking route or passenger count';
  END IF;
END //
DELIMITER ;

