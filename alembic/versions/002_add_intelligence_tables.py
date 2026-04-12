"""Add intelligence tables for anomaly detection and alerting.

Revision ID: 002_add_intelligence_tables
Revises: b50ee4442de0_initial
Create Date: 2026-04-11 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '002_add_intelligence_tables'
down_revision = 'b50ee4442de0_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Upgrade database with intelligence tables."""
    
    # Extend devices table with new fields for classification
    op.add_column('devices', sa.Column('os_family', sa.String(), nullable=True))
    op.add_column('devices', sa.Column('open_ports', postgresql.ARRAY(sa.String()), nullable=True))
    op.add_column('devices', sa.Column('confidence_score', sa.Float(), nullable=True, server_default='0.5'))
    op.add_column('devices', sa.Column('device_classification', postgresql.ARRAY(sa.String()), nullable=True))
    op.add_column('devices', sa.Column('last_scan_time', sa.DateTime(timezone=True), nullable=True))
    
    # Create device_baselines table for anomaly detection
    op.create_table(
        'device_baselines',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('device_mac', sa.String(), nullable=False),
        sa.Column('time_of_day', sa.String(), nullable=True),  # 'morning', 'afternoon', 'evening', 'night'
        sa.Column('day_of_week', sa.String(), nullable=True),  # 'weekday', 'weekend'
        sa.Column('avg_bytes_sent', sa.BigInteger(), nullable=True),
        sa.Column('avg_bytes_received', sa.BigInteger(), nullable=True),
        sa.Column('std_dev_sent', sa.Float(), nullable=True),
        sa.Column('std_dev_received', sa.Float(), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['device_mac'], ['devices.mac_address'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('device_mac', 'time_of_day', 'day_of_week', name='uq_baseline_device_time')
    )
    op.create_index('idx_baselines_device', 'device_baselines', ['device_mac'])
    
    # Create anomalies table for tracking detected issues
    op.create_table(
        'anomalies',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('device_mac', sa.String(), nullable=True),
        sa.Column('anomaly_type', sa.String(), nullable=False),  # 'high_traffic', 'offline', 'port_scan', etc.
        sa.Column('severity', sa.String(), nullable=False),  # 'info', 'warning', 'critical'
        sa.Column('description', sa.String(), nullable=True),
        sa.Column('baseline_value', sa.Float(), nullable=True),
        sa.Column('observed_value', sa.Float(), nullable=True),
        sa.Column('confidence_score', sa.Float(), nullable=True, server_default='0.8'),
        sa.Column('detected_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('root_cause', sa.String(), nullable=True),
        sa.CheckConstraint("severity IN ('info', 'warning', 'critical')", name='check_anomaly_severity'),
        sa.ForeignKeyConstraint(['device_mac'], ['devices.mac_address'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_anomalies_device', 'anomalies', ['device_mac'])
    op.create_index('idx_anomalies_type', 'anomalies', ['anomaly_type'])
    op.create_index('idx_anomalies_detected', 'anomalies', ['detected_at'])
    op.create_index('idx_anomalies_severity', 'anomalies', ['severity'])
    
    # Create alerts table for active alerts
    op.create_table(
        'alerts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('device_mac', sa.String(), nullable=True),
        sa.Column('alert_type', sa.String(), nullable=False),  # 'threshold', 'anomaly', 'event'
        sa.Column('rule_id', sa.String(), nullable=True),
        sa.Column('title', sa.String(), nullable=False),
        sa.Column('description', sa.String(), nullable=True),
        sa.Column('threshold_value', sa.Float(), nullable=True),
        sa.Column('current_value', sa.Float(), nullable=True),
        sa.Column('status', sa.String(), nullable=True, server_default='active'),  # 'active', 'acknowledged', 'resolved'
        sa.Column('severity', sa.String(), nullable=True, server_default='warning'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('acknowledged_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['device_mac'], ['devices.mac_address'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_alerts_device', 'alerts', ['device_mac'])
    op.create_index('idx_alerts_status', 'alerts', ['status'])
    op.create_index('idx_alerts_severity', 'alerts', ['severity'])
    
    # Create device_relationships table for topology
    op.create_table(
        'device_relationships',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('source_mac', sa.String(), nullable=False),
        sa.Column('target_mac', sa.String(), nullable=False),
        sa.Column('relationship_type', sa.String(), nullable=True),  # 'gateway_of', 'talks_to', 'depends_on'
        sa.Column('strength', sa.Float(), nullable=True),  # 0-1 confidence
        sa.Column('first_observed', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('last_observed', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['source_mac'], ['devices.mac_address'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['target_mac'], ['devices.mac_address'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_relationships_source', 'device_relationships', ['source_mac'])
    op.create_index('idx_relationships_target', 'device_relationships', ['target_mac'])
    op.create_index('idx_relationships_type', 'device_relationships', ['relationship_type'])
    
    # Add critical indices for performance
    op.create_index('idx_devices_last_seen', 'devices', ['last_seen'])
    op.create_index('idx_devices_confidence', 'devices', ['confidence_score'])


def downgrade() -> None:
    """Downgrade database schema."""
    
    # Drop new tables
    op.drop_table('device_relationships')
    op.drop_table('alerts')
    op.drop_table('anomalies')
    op.drop_table('device_baselines')
    
    # Remove new columns from devices table
    op.drop_column('devices', 'last_scan_time')
    op.drop_column('devices', 'device_classification')
    op.drop_column('devices', 'confidence_score')
    op.drop_column('devices', 'open_ports')
    op.drop_column('devices', 'os_family')
