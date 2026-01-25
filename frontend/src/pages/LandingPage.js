import { Link } from 'react-router-dom';
import { Button } from '../components/ui/button';
import { Users, Calendar, Dice6, ArrowRight } from 'lucide-react';

export const LandingPage = () => {
  return (
    <div className="min-h-screen bg-background relative overflow-hidden">
      {/* Hero gradient background */}
      <div className="absolute inset-0 hero-gradient" />
      <div className="absolute inset-0 subtle-glow" />
      
      {/* Navigation */}
      <nav className="relative z-10 glass border-b border-white/10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-2">
              <Dice6 className="h-8 w-8 text-primary" />
              <span className="text-xl font-bold text-foreground">BoardGame Hub</span>
            </div>
            <div className="flex items-center gap-4">
              <Link to="/auth">
                <Button variant="ghost" className="text-foreground hover:text-primary" data-testid="login-nav-btn">
                  Login
                </Button>
              </Link>
              <Link to="/auth?mode=register">
                <Button className="rounded-full bg-primary hover:bg-primary/90 btn-hover" data-testid="signup-nav-btn">
                  Get Started
                </Button>
              </Link>
            </div>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative z-10 pt-20 pb-32 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto">
          <div className="grid lg:grid-cols-2 gap-12 items-center">
            <div className="space-y-8 animate-fade-in">
              <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold text-foreground leading-tight">
                Organize Your
                <span className="text-primary block">Game Nights</span>
                Effortlessly
              </h1>
              <p className="text-lg text-muted-foreground max-w-xl">
                Create play groups, schedule sessions, vote on dates and games, 
                and manage your board game collection — all in one place.
              </p>
              <div className="flex flex-wrap gap-4">
                <Link to="/auth?mode=register">
                  <Button size="lg" className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2" data-testid="hero-cta-btn">
                    Start Organizing <ArrowRight className="h-5 w-5" />
                  </Button>
                </Link>
                <Link to="/auth">
                  <Button size="lg" variant="outline" className="rounded-full border-border hover:bg-accent" data-testid="hero-login-btn">
                    Sign In
                  </Button>
                </Link>
              </div>
            </div>
            
            <div className="relative animate-fade-in animation-delay-200">
              <div className="aspect-[4/3] rounded-2xl overflow-hidden border border-border shadow-2xl">
                <img 
                  src="https://images.unsplash.com/photo-1769288361254-abb4783a6070?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjAzNzl8MHwxfHNlYXJjaHwxfHxib2FyZCUyMGdhbWUlMjBjb2xsZWN0aW9uJTIwc2hlbGYlMjBtb2Rlcm58ZW58MHx8fHwxNzY5MzQxMDEyfDA&ixlib=rb-4.1.0&q=85"
                  alt="Board game collection"
                  className="w-full h-full object-cover"
                />
              </div>
              <div className="absolute -bottom-6 -left-6 bg-card border border-border rounded-xl p-4 shadow-lg">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-full bg-primary/20 flex items-center justify-center">
                    <Users className="h-5 w-5 text-primary" />
                  </div>
                  <div>
                    <p className="text-sm font-medium text-foreground">Active Groups</p>
                    <p className="text-2xl font-bold text-primary">1,247</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="relative z-10 py-24 px-4 sm:px-6 lg:px-8 bg-card/50">
        <div className="max-w-7xl mx-auto">
          <div className="text-center mb-16 animate-fade-in">
            <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
              Everything You Need
            </h2>
            <p className="text-muted-foreground max-w-2xl mx-auto">
              From organizing groups to tracking your collection, we've got you covered.
            </p>
          </div>
          
          <div className="grid md:grid-cols-3 gap-8 stagger-children">
            <FeatureCard 
              icon={<Users className="h-6 w-6" />}
              title="Play Groups"
              description="Create and manage groups with your friends. Invite members via shareable links and organize game nights together."
              image="https://images.pexels.com/photos/8111328/pexels-photo-8111328.jpeg"
            />
            <FeatureCard 
              icon={<Calendar className="h-6 w-6" />}
              title="Session Planning"
              description="Schedule game sessions with polls for dates and games. Everyone votes, and the best option wins."
              image="https://images.pexels.com/photos/8111324/pexels-photo-8111324.jpeg"
            />
            <FeatureCard 
              icon={<Dice6 className="h-6 w-6" />}
              title="Game Library"
              description="Build your collection manually or import from BoardGameGeek. Filter by players, weight, and time."
              image="https://images.unsplash.com/photo-1698226929469-89f978943470?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjAzNzl8MHwxfHNlYXJjaHwyfHxib2FyZCUyMGdhbWUlMjBjb2xsZWN0aW9uJTIwc2hlbGYlMjBtb2Rlcm58ZW58MHx8fHwxNzY5MzQxMDEyfDA&ixlib=rb-4.1.0&q=85"
            />
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="relative z-10 py-24 px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center animate-fade-in">
          <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-6">
            Ready to Roll the Dice?
          </h2>
          <p className="text-lg text-muted-foreground mb-8">
            Join thousands of board game enthusiasts organizing better game nights.
          </p>
          <Link to="/auth?mode=register">
            <Button size="lg" className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2" data-testid="cta-signup-btn">
              Create Free Account <ArrowRight className="h-5 w-5" />
            </Button>
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="relative z-10 border-t border-border py-8 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Dice6 className="h-6 w-6 text-primary" />
            <span className="font-semibold text-foreground">BoardGame Hub</span>
          </div>
          <p className="text-sm text-muted-foreground">
            © 2025 BoardGame Hub. All rights reserved.
          </p>
        </div>
      </footer>
    </div>
  );
};

const FeatureCard = ({ icon, title, description, image }) => (
  <div className="group bg-card border border-border rounded-xl overflow-hidden card-hover">
    <div className="aspect-video overflow-hidden">
      <img 
        src={image} 
        alt={title}
        className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
      />
    </div>
    <div className="p-6">
      <div className="h-12 w-12 rounded-lg bg-primary/10 flex items-center justify-center text-primary mb-4">
        {icon}
      </div>
      <h3 className="text-xl font-semibold text-foreground mb-2">{title}</h3>
      <p className="text-muted-foreground">{description}</p>
    </div>
  </div>
);
