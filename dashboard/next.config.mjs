/** @type {import('next').NextConfig} */
const nextConfig = {
  experimental: {
    allowedHosts: ['.monkeycode-ai.live']
  },
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://127.0.0.1:8787/api/:path*'
      },
      {
        source: '/ws/:path*',
        destination: 'http://127.0.0.1:8787/ws/:path*'
      }
    ]
  }
}

export default nextConfig
