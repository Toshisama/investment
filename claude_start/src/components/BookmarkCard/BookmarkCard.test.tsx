import { render, screen } from '@testing-library/react';
import { BookmarkCard } from './index';

describe('BookmarkCard', () => {
  const defaultProps = {
    title: 'Example Site',
    url: 'https://example.com',
    description: 'A useful example website',
    tags: ['demo', 'reference'],
  };

  it('renders the title and url', () => {
    render(<BookmarkCard {...defaultProps} />);
    expect(screen.getByText('Example Site')).toBeInTheDocument();
    expect(screen.getByText('https://example.com')).toBeInTheDocument();
  });

  it('renders description when provided', () => {
    render(<BookmarkCard {...defaultProps} />);
    expect(screen.getByText('A useful example website')).toBeInTheDocument();
  });

  it('renders no description when not provided', () => {
    render(
      <BookmarkCard title="Test" url="https://test.com" />
    );
    expect(
      screen.queryByText('A useful example website')
    ).not.toBeInTheDocument();
  });

  it('renders all tags', () => {
    render(<BookmarkCard {...defaultProps} />);
    expect(screen.getByText('demo')).toBeInTheDocument();
    expect(screen.getByText('reference')).toBeInTheDocument();
  });

  it('renders no tags when not provided', () => {
    render(<BookmarkCard title="Test" url="https://test.com" />);
    const tagContainer = document.querySelector('.flex-wrap');
    expect(tagContainer).toBeNull();
  });
});
