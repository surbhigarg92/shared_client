package main

import (
	"context"
	"log"
	"net"

	pb "spannerwrapper/spannerproxy"

	spanner "cloud.google.com/go/spanner"
	"google.golang.org/api/iterator"
	"google.golang.org/grpc"
)

type server struct {
	pb.UnimplementedSpannerProxyServer
	client *spanner.Client
}

func (s *server) ExecuteSql(ctx context.Context, req *pb.ExecuteSqlRequest) (*pb.ExecuteSqlResponse, error) {
	stmt := spanner.Statement{SQL: req.Sql}
	iter := s.client.Single().Query(ctx, stmt)
	defer iter.Stop()

	rows := []*pb.Row{}
	for {
		row, err := iter.Next()
		if err == iterator.Done {
			break
		}
		if err != nil {
			return nil, err
		}
		cols := row.Size()
		values := make([]string, cols)
		for i := 0; i < cols; i++ {
			var val string
			row.Column(i, &val)
			values[i] = val
		}
		rows = append(rows, &pb.Row{Values: values})
	}

	return &pb.ExecuteSqlResponse{Rows: rows}, nil
}

func main() {
	ctx := context.Background()
	db := "projects/PROJECT_ID/instances/INSTANCE_ID/databases/DATABASE_ID"
	client, err := spanner.NewClient(ctx, db)
	if err != nil {
		log.Fatalf("Failed to create Spanner client: %v", err)
	}
	defer client.Close()

	lis, err := net.Listen("unix", "/tmp/spannerproxy.sock")
	if err != nil {
		log.Fatalf("Failed to listen: %v", err)
	}

	grpcServer := grpc.NewServer()
	pb.RegisterSpannerProxyServer(grpcServer, &server{client: client})

	log.Println("Server listening on /tmp/spannerproxy.sock")
	if err := grpcServer.Serve(lis); err != nil {
		log.Fatalf("Failed to serve: %v", err)
	}
}
