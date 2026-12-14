mod config;
mod error;
mod mqtt_client;
mod modbus_client;

use tracing::{error, info};

use crate::config::Config;
use crate::mqtt_client::MqttBridge;
use crate::modbus_client::ModbusBridge;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    // Initialize logging
    tracing_subscriber::fmt::init();
    
    info!("🔋 Necro-SCADA Middleware Bridge starting...");

    // Load configuration
    let config = Config::load()?;
    info!("Configuration loaded");

    // Initialize bridges
    let mut mqtt_bridge = MqttBridge::new(config.clone()).await?;
    let mut modbus_bridge = ModbusBridge::new(config.clone()).await?;

    let mut interval = tokio::time::interval(tokio::time::Duration::from_secs(1));

    info!("🚀 Middleware bridge running. Press Ctrl+C to stop.");

    loop {
        tokio::select! {
            result = mqtt_bridge.poll_setpoint() => {
                match result {
                    Ok(Some(setpoint)) => {
                        info!("Received AI setpoint: {} ({}A)", setpoint, setpoint as f32 / 10.0);
                        if let Err(e) = modbus_bridge.write_ai_target_current(setpoint).await {
                            error!("Failed to write AI target: {}", e);
                        }
                    }
                    Ok(None) => {}
                    Err(e) => {
                        error!("MQTT event loop error: {}", e);
                        tokio::time::sleep(tokio::time::Duration::from_secs(1)).await;
                    }
                }
            }
            _ = interval.tick() => {
                match modbus_bridge.read_battery_snapshot().await {
                    Ok((temp, actual_current, max_current, critical_temp)) => {
                        info!("Battery temp: {} ({}°C)", temp, temp as f32 / 10.0);
                        if let Err(e) = mqtt_bridge
                            .publish_sensor_data(
                                temp,
                                actual_current,
                                max_current,
                                critical_temp,
                            )
                            .await
                        {
                            error!("Failed to publish sensor data: {}", e);
                        }
                    }
                    Err(e) => error!("Failed to read battery temp: {}", e),
                }
            }

        }
    }
}