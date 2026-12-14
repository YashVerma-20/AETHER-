import { Link } from 'react-router-dom';
import { Button } from '../components/ui/Button';
import { EmptyState } from '../components/ui/States';

export default function NotFoundPage() {
  return (
    <div className="glass-panel rounded-panel p-6">
      <EmptyState title="This page does not exist" body="Check the address, or return to the dashboard." action={<Link to="/dashboard"><Button variant="primary">Go to dashboard</Button></Link>} />
    </div>
  );
}
