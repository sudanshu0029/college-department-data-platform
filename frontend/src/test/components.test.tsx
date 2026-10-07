import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import { SummaryCard } from '@/components/dashboard/SummaryCard';
import { StatusChart } from '@/components/dashboard/StatusChart';
import { CategoryTable } from '@/components/dashboard/CategoryTable';

describe('Dashboard Components Unit Tests', () => {
  describe('SummaryCard', () => {
    it('renders title, value, subtitle, and icon properly', () => {
      render(
        <SummaryCard
          title="Approval Rate"
          value="45.5%"
          subtitle="Accredited rate"
          icon="📈"
          variant="approved"
        />
      );

      expect(screen.getByText('Approval Rate')).toBeInTheDocument();
      expect(screen.getByText('45.5%')).toBeInTheDocument();
      expect(screen.getByText('Accredited rate')).toBeInTheDocument();
      expect(screen.getByText('📈')).toBeInTheDocument();
    });
  });

  describe('StatusChart', () => {
    it('renders status items and counts', () => {
      const data = [
        { status: 'APPROVED', submission_count: 10 },
        { status: 'REJECTED', submission_count: 2 },
        { status: 'PENDING_REVIEW', submission_count: 3 },
        { status: 'DRAFT', submission_count: 5 },
      ];

      render(<StatusChart data={data} isLoading={false} error={null} />);

      expect(screen.getByText(/submission status distribution/i)).toBeInTheDocument();
      expect(screen.getByText('Approved')).toBeInTheDocument();
      expect(screen.getByText('10')).toBeInTheDocument();
      expect(screen.getByText('20 Submissions')).toBeInTheDocument();
    });
  });

  describe('CategoryTable', () => {
    it('renders category rows and rates correctly', () => {
      const categories = [
        {
          category_key: 1,
          category_name: 'Research Paper',
          submission_count: 10,
          approved_count: 8,
          rejected_count: 1,
          pending_count: 1,
        },
      ];

      render(<CategoryTable categories={categories} isLoading={false} error={null} />);

      expect(screen.getByText('Research Paper')).toBeInTheDocument();
      expect(screen.getByText('10')).toBeInTheDocument();
      expect(screen.getByText('8')).toBeInTheDocument();
      expect(screen.getByText('80%')).toBeInTheDocument();
    });
  });
});
