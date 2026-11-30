import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "사무실 의자 운동 페이지",
  description: "사무실 의자에서 하는 운동을 공유하고, 방문자가 운동에 댓글을 남길 수 있다. 운동에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
