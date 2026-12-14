use rumqttc::{AsyncClient, Event, EventLoop, Incoming, MqttOptions, QoS};
use std::time::Duration;
use std::time::{SystemTime, UNIX_EPOCH};
use tracing::info;

use crate::config::Config;
use crate::error::Result;

pub struct MqttBridge {
    client: AsyncClient,
    eventloop: EventLoop,
    config: Config,
}

impl MqttBridge {
    pub async fn new(config: Config) -> Result<Self> {
        let mut mqttoptions = MqttOptions::new(
            &config.mqtt.client_id,
            &config.mqtt.broker_host,
            config.mqtt.broker_port,
        );
        mqttoptions.set_keep_alive(Duration::from_secs(5));

        let (client, eventloop) = AsyncClient::new(mqttoptions, 10);

        client
            .subscribe(&config.mqtt.topics.setpoint, QoS::AtLeastOnce)
            .await?;

        info!("Configured MQTT broker at {}:{}",
            config.mqtt.broker_host, config.mqtt.broker_port);

        Ok(Self {
            client,
            eventloop,
            config,
        })
    }

    pub async fn poll_setpoint(&mut self) -> Result<Option<i16>> {
        let event = self.eventloop.poll().await?;
        if let Event::Incoming(Incoming::Publish(publish)) = event {
            if publish.topic == self.config.mqtt.topics.setpoint {
                #[derive(serde::Deserialize)]
                struct Setpoint {
                    current_int: i32,
                }

                let command: Setpoint = serde_json::from_slice(&publish.payload)?;
                if !(0..=i16::MAX as i32).contains(&command.current_int) {
                    return Err(crate::error::MiddlewareError::Config(
                        "current_int must be between 0 and 32767".to_string(),
                    ));
                }
                return Ok(Some(command.current_int as i16));
            }
        }
        Ok(None)
    }

    pub async fn publish_sensor_data(
        &self,
        temp: i16,
        actual_current: i16,
        max_current: i16,
        critical_temp: i16,
    ) -> Result<()> {
        let timestamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|error| {
                crate::error::MiddlewareError::Connection(error.to_string())
            })?
            .as_secs();
        let payload = serde_json::json!({
            "temperature_c": temp as f32 / 10.0,
            "actual_current_a": actual_current as f32 / 10.0,
            "max_current_a": max_current as f32 / 10.0,
            "plc_critical_temp_c": critical_temp as f32 / 10.0,
            "timestamp": timestamp
        });

        self.client
            .publish(
                &self.config.mqtt.topics.sensors,
                QoS::AtLeastOnce,
                false,
                payload.to_string(),
            )
            .await?;

        Ok(())
    }
}