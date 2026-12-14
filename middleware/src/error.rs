use thiserror::Error;

#[derive(Error, Debug)]
pub enum MiddlewareError {
    #[error("MQTT error: {0}")]
    Mqtt(#[from] rumqttc::ClientError),

    #[error("MQTT connection error: {0}")]
    MqttConnection(#[from] rumqttc::ConnectionError),

    #[error("Invalid MQTT payload: {0}")]
    Payload(#[from] serde_json::Error),

    #[error("Modbus error: {0}")]
    Modbus(#[from] std::io::Error),

    #[error("Invalid network address: {0}")]
    Address(#[from] std::net::AddrParseError),

    #[error("Configuration error: {0}")]
    Config(String),

    #[error("Connection error: {0}")]
    Connection(String),
}

pub type Result<T> = std::result::Result<T, MiddlewareError>;