import React from 'react';
import { profileDateKey } from '../../lib/profileDate';
import {
  Edit3,
  Flame,
  Heart,
  Dumbbell,
  Sparkles,
  Moon,
  Zap,
  Printer,
  Stethoscope,
} from 'lucide-react';
import { ProfileData } from './ProfileTypes';
import { StatusBadge, Button } from '../ui';

export interface ProfileHeroCardProps {
  profile: ProfileData;
  isEditing: boolean;
  onToggleEdit: () => void;
  onOpenDoctorBriefing?: () => void;
}

const GOAL_LABELS: Record<string, { label: string; icon: React.ElementType }> = {
  cardiovascular: { label: 'Saúde Cardiovascular', icon: Heart },
  hypertrophy: { label: 'Hipertrofia & Força', icon: Dumbbell },
  phenoage: { label: 'Acompanhar PhenoAge', icon: Sparkles },
  metabolism: { label: 'Otimização Metabólica', icon: Flame },
  sleep: { label: 'Sono Reparador', icon: Moon },
  default: { label: 'Longevidade Saudável', icon: Zap },
};

export const ProfileHeroCard: React.FC<ProfileHeroCardProps> = ({
  profile,
  isEditing,
  onToggleEdit,
  onOpenDoctorBriefing,
}) => {
  const protocol = profile.protocol || {
    status: '',
    start_date: profile.protocol_start_date,
    streak_days: null,
    longevity_goals: profile.longevity_goals || [],
  };

  const start = protocol.start_date?.slice(0, 10);
  const started = Boolean(start && start <= profileDateKey(profile.timezone) && protocol.streak_days != null && protocol.streak_days >= 0);
  const initial = profile.name ? profile.name[0].toUpperCase() : 'P';
  const goals = protocol.longevity_goals && protocol.longevity_goals.length > 0
    ? protocol.longevity_goals
    : profile.longevity_goals && profile.longevity_goals.length > 0
    ? profile.longevity_goals
    : [];

  return (
    <div
      className="profile-identity"
      role="region"
      aria-label="Identidade do Usuário e Protocolo"
    >
      <div className="profile-identity-layout">
        {/* Identidade / Avatar / Informações Principais */}
        <div className="profile-identity-person">
          {profile.avatar_url ? (
            <img
              src={profile.avatar_url}
              alt={profile.name}
              className="profile-portrait object-cover"
            />
          ) : (
            <div className="profile-portrait" aria-hidden="true">
              {initial}
            </div>
          )}

          <div className="min-w-0 space-y-1.5">
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="profile-identity-name">
                {profile.name}
              </h2>
              <StatusBadge variant={started ? "success" : "neutral"} dot>
                {started ? protocol.status || 'Protocolo iniciado' : protocol.start_date ? 'Início não confirmado' : 'Protocolo sem data de início'}
              </StatusBadge>
            </div>

            <p className="text-sm text-content-secondary [overflow-wrap:anywhere]">
              {profile.email || 'Sem e-mail'}
              {started && protocol.streak_days !== undefined && protocol.streak_days !== null && protocol.streak_days > 0 && (
                <span className="ml-2 font-medium text-brand">
                  • Dia {protocol.streak_days} contínuo
                </span>
              )}
            </p>

            {/* Metas Prioritárias de Longevidade */}
            {goals.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 pt-1">
                <span className="text-sm font-semibold text-content-secondary">
                  Foco:
                </span>
                {goals.map((goalKey) => {
                  const item = GOAL_LABELS[goalKey.toLowerCase()] || {
                    label: goalKey,
                    icon: Zap,
                  };
                  const IconComponent = item.icon;
                  return (
                    <span
                      key={goalKey}
                      className="profile-goal-tag"
                    >
                      <IconComponent className="h-3 w-3" aria-hidden="true" />
                      <span className="[overflow-wrap:anywhere]">{item.label}</span>
                    </span>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Barra de Ações Rápidas */}
        <div className="profile-identity-actions">
          {onOpenDoctorBriefing && (
            <Button
              type="button"
              variant="primary"
              size="sm"
              onClick={onOpenDoctorBriefing}
              leftIcon={Stethoscope}
            >
              Resumo para consulta
            </Button>
          )}

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => window.print()}
            leftIcon={Printer}
          >
            Imprimir Ficha
          </Button>

          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={onToggleEdit}
            leftIcon={Edit3}
            aria-expanded={isEditing}
          >
            {isEditing ? 'Cancelar Edição' : 'Editar Perfil'}
          </Button>
        </div>
      </div>
    </div>
  );
};
