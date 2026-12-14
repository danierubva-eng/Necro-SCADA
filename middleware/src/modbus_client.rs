use tokio_modbus::prelude::*;
use tokio_modbus::client::Context;
use std::net::SocketAddr;
use tracing::info;

use crate::config::Config;
use crate::error::Result;

pub struct ModbusBridge {
    client: Context,
    config: Config,
}

impl ModbusBridge {
    pub async fn new(config: Config) -> Result<Self> {
        let socket_addr = SocketAddr::from((
            config.modbus.host.parse::<std::net::IpAddr>()?,
            config.modbus.port,
        ));

        let client = tcp::connect(socket_addr).await?;
        
        info!("Connected to Modbus TCP at {}:{}", 
            config.modbus.host, config.modbus.port);

        Ok(Self { client, config })
    }

    pub async fn read_battery_snapshot(&mut self) -> Result<(i16, i16, i16, i16)> {
        let start = self.config.plc.registers.battery_temp;
        let data = self.client.read_holding_registers(start, 5).await?;
        if data.len() < 5 {
            return Err(crate::error::MiddlewareError::Config(
                "PLC returned an incomplete battery telemetry block".to_string(),
            ));
        }
        let actual_current = self.read_actual_current().await?;
        Ok((
            data[0] as i16,
            actual_current,
            data[2] as i16,
            data[4] as i16,
        ))
    }

    pub async fn read_actual_current(&mut self) -> Result<i16> {
        let register = self.config.plc.registers.actual_current;
        let data = self.client.read_holding_registers(register, 1).await?;
        data.first()
            .copied()
            .map(|value| value as i16)
            .ok_or_else(|| {
                crate::error::MiddlewareError::Config(
                    "PLC returned no actual current register".to_string(),
                )
            })
    }

    pub async fn write_ai_target_current(&mut self, target: i16) -> Result<()> {
        if target < 0 {
            return Err(crate::error::MiddlewareError::Config(
                "AI target current cannot be negative".to_string(),
            ));
        }
        let target_register = self.config.plc.registers.ai_target_current;
        let heartbeat_register = self.config.plc.registers.ai_command_heartbeat;
        let heartbeat = self
            .client
            .read_holding_registers(heartbeat_register, 1)
            .await?
            .first()
            .copied()
            .ok_or_else(|| {
                crate::error::MiddlewareError::Config(
                    "PLC returned no command heartbeat register".to_string(),
                )
            })?;
        self.client
            .write_single_register(target_register, target as u16)
            .await?;
        self.client
            .write_single_register(heartbeat_register, heartbeat.wrapping_add(1))
            .await?;
        
        info!("Wrote AI target current: {} ({}A)", target, target as f32 / 10.0);
        
        Ok(())
    }
}